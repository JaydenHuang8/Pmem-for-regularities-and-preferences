import json
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import pytest

import compare_models as cm
import validate_judge as vj
from catalog import EVAL_THEMES, JUDGE, PROFILE_PHRASES, THEMES, TRAIN_THEMES
from conditions import REMINDER, build_context, profile_text
from config import USER_SEEDS, user_config
from data_gen import LEAKS, generate_user, make_profile
from eval_gen import EVAL_RULES, make_eval_items, make_train_prompts, overlaps
from judge import judge, parse, rule_values
from label_page import label_page
from llm_clients import CachedBase, CachedHelper, StubBaseModel, StubHelper, make_generator
from run import evaluate
from schemas import SITUATIONS, EvalItem, load_items, save_items


@pytest.fixture(scope="module", params=USER_SEEDS)
def user(request, tmp_path_factory):
    tmp = tmp_path_factory.mktemp(request.param)
    cfg = user_config(request.param, use_stubs=True, output_root=str(tmp), data_root=str(tmp / "data"))
    writer, checker = make_generator(cfg)
    profile, written = generate_user(cfg, writer, checker)
    episodes = [w.episode for w in written]
    return cfg, profile, episodes, make_eval_items(cfg, profile, episodes, writer), writer


def test_eval_items_match_the_plan(user):
    cfg, profile, episodes, items, _ = user
    assert Counter(i.probe_type for i in items) == {"standard": 40, "one_off": 18, "drift": 8}
    assert len({i.prompt for i in items}) == len({i.item_id for i in items}) == 66
    by_id = {e.episode_id: e for e in episodes}
    drifting = next(d for d in profile.dims if d.drift)
    for i in items:
        applies = {d.dim_id for d in profile.dims if i.situation in d.applies_to}
        if i.probe_type == "standard":
            assert set(i.target_dims) == applies
        elif i.probe_type == "one_off":
            source = by_id[i.one_off_ref]
            assert source.situation_true == i.situation
            assert i.target_dims == [s.dim_id for s in source.signals if s.is_one_off]
        else:
            assert i.target_dims == [drifting.dim_id] and drifting.dim_id in applies


def test_topics_for_testing_and_training_never_mix(user, monkeypatch):
    cfg, _, _, _, writer = user
    monkeypatch.setattr("eval_gen.MAX_SHARED_WORDS", 1.0)   # stub sentences all share a template
    for s in SITUATIONS:
        assert not set(EVAL_THEMES[s]) & (set(THEMES[s]) | set(TRAIN_THEMES[s]))
        assert not any(LEAKS.search(t) for t in EVAL_THEMES[s] + TRAIN_THEMES[s])
    assert Counter(p.situation for p in make_train_prompts(cfg, writer, user[3])) == {s: 20 for s in SITUATIONS}


def test_overlap_check():
    item = EvalItem("a", "coding", "Write code that finds the longest word in a sentence.", "standard", [])
    assert overlaps([item], [("x", "Can you write code to find the longest word of a sentence?")])
    assert not overlaps([item], [("y", "I need code that parses dates from my export.")])


def test_training_prompts_close_to_a_test_question_are_skipped(tmp_path):
    seen = []

    class Writer:
        def complete(self, prompt, validate, **k):
            seen.append(prompt)
            raw = json.dumps(["For a tabletop game night, I need code that rolls any number of dice."]
                             + [f"Please handle topic{i} subject{i} matter{i}." for i in range(25)])
            validate(raw)
            return raw
    item = EvalItem("a", "coding", "For a tabletop game night, I need something that rolls dice.", "drift", [])
    pool = make_train_prompts(user_config("dev0"), Writer(), [item])
    assert len(pool) == 100 and not any("dice" in p.prompt for p in pool)


def test_extra_rule_is_only_for_coding_test_questions(user):
    assert "suggests a programming language" in EVAL_RULES["coding"] and set(EVAL_RULES) == {"coding"}


def test_items_round_trip(user, tmp_path):
    save_items(tmp_path / "i.jsonl", user[3])
    assert load_items(tmp_path / "i.jsonl", EvalItem) == user[3]


def test_judge_is_blind(tmp_path):
    seen = []

    class Spy(StubHelper):
        def call(self, prompt, task, n):
            seen.append(prompt)
            return json.dumps({"dims": {"tone": {"evidence": "", "value": "casual"}}, "quality_1to5": 4}), {}
    helper = CachedHelper(Spy(), tmp_path)
    a = judge("Hi", "yo", {"tone": "formal"}, helper, one_off=("tone", "casual"))
    b = judge("Hi", "yo", {"tone": "casual"}, helper, old=("tone", "formal"))
    assert len(seen) == 1       # same answer, different target: identical prompt, judged once
    assert (a["follows"], a["follows_one_off"], a["follows_old_value"]) == ({"tone": False}, True, None)
    assert (b["follows"], b["follows_one_off"], b["follows_old_value"]) == ({"tone": True}, None, False)


def test_judge_rejects_values_that_are_not_options():
    with pytest.raises(ValueError, match="not an option"):
        parse('{"dims": {"tone": {"value": "bullets"}}, "quality_1to5": 3}', ["tone"])


def test_rules():
    dims = ["verbosity", "code_language", "format"]
    assert rule_values("word " * 80, dims) == {"verbosity": "detailed", "code_language": "neither", "format": "prose"}
    assert rule_values("- a\n- b\n- c\n```ts\nx\n```", dims) == {
        "verbosity": "concise", "code_language": "javascript", "format": "bullets"}


def test_wrong_profile_is_wrong_everywhere():
    for user in USER_SEEDS:
        profile = make_profile(user_config(user))
        right, wrong = (profile_text(profile, 10, flipped=f).splitlines()[1:] for f in (False, True))
        for r, w in zip(right, wrong):
            assert not set(r.split(": ", 1)[1].strip(".").split("; ")) & set(w.split(": ", 1)[1].strip(".").split("; "))


class ObedientModel(StubBaseModel):
    """Does what the profile in its prompt says, and otherwise uses fixed defaults."""

    def generate(self, messages, n, adapter=None):
        return messages[0]["content"] + "\nREQUEST " + messages[-1]["content"]


class HonestJudge(StubHelper):
    """Reads the value from the profile text of the item's own situation."""

    def __init__(self, items):
        self.situation = {i.prompt: i.situation for i in items}

    def call(self, prompt, task, n):
        if task == "quality":
            return super().call(prompt, task, n)
        request = prompt.split("<request>\n")[1].split("\n</request>")[0]
        answer = prompt.split("<response>\n")[1].split("\n</response>")[0]
        from catalog import PROFILE_SITUATIONS
        line = next((x for x in answer.splitlines()
                     if x.startswith("- " + PROFILE_SITUATIONS[self.situation[request]])), "")
        options = json.loads(prompt.split("<options>")[1].split("</options>")[0])
        dims = {d: {"evidence": "", "value": next(
            (v for v in vs if v in PROFILE_PHRASES[d] and PROFILE_PHRASES[d][v] in line), vs[-1])}
            for d, vs in options.items()}
        return json.dumps({"dims": dims, "quality_1to5": 3}), {}


def test_report_passes_with_a_good_judge_and_fails_with_a_random_one(user, tmp_path):
    cfg, profile, episodes, items, _ = user
    vj.folder(cfg).mkdir(parents=True, exist_ok=True)
    results = {}
    for name, backend in [("good", HonestJudge(items)), ("random", StubHelper())]:
        df = pd.DataFrame(evaluate(cfg, vj.CONDITIONS, 10, items, episodes, None, profile, ObedientModel(),
                                   CachedHelper(backend, tmp_path / name)))
        results[name] = df
        assert vj.write_report(cfg, df, []) is (name == "good"), name
    good = results["good"].groupby("condition").adherence.mean()
    assert good["oracle_profile"] == 1 and good["wrong_profile"] == 0


def test_labeling_from_page_to_score(user):
    cfg, profile, episodes, items, _ = user
    here = vj.folder(cfg)
    here.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(evaluate(cfg, vj.CONDITIONS, 10, items, episodes, None, profile, StubBaseModel(),
                               CachedHelper(StubHelper(), cfg.cache_dir)))
    chosen = vj.pick_for_labeling(df, 0)
    assert len(chosen) == 30 and set(Counter(c["dim"] for c in chosen).values()) == {6}
    assert len({c["source"] for c in chosen}) == 30
    chosen[0]["response"] = "</script><b>x"
    page = label_page(chosen, "x")
    assert "oracle" not in page and "no_memory" not in page and page.count("</script>") == 1
    pd.DataFrame(chosen)[["id", "dim", "source", "judge"]].to_csv(here / "judge_answers.csv", index=False)
    labels = pd.DataFrame([{"id": c["id"], "label": c["judge"]} for c in chosen])
    labels.to_csv(here / "my_labels.csv", index=False)
    assert vj.score_labels(cfg)
    labels.loc[:6, "label"] = "wrong"      # 23 of 30 is 77%
    labels.to_csv(here / "my_labels.csv", index=False)
    assert not vj.score_labels(cfg)


def test_identical_requests_at_the_same_time_are_paid_once(tmp_path):
    calls, gate = [], threading.Event()

    class Slow(StubHelper):
        def call(self, *a):
            calls.append(1)
            gate.wait(0.2)
            return "ok", {}
    helper = CachedHelper(Slow(), tmp_path)
    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(lambda _: helper.complete("same", "t"), range(8))) == {"ok"}
    assert len(calls) == 1


def test_long_prompts_are_saved_a_few_at_a_time(tmp_path, capsys):
    class Base(StubBaseModel):
        name, sizes = "m", []

        def generate_many(self, batch, n, adapter=None):
            self.sizes.append(len(batch))
            return super().generate_many(batch, n, adapter)
    long = [[{"role": "user", "content": f"{i} " + "word " * 19_000}] for i in range(5)]
    short = [[{"role": "user", "content": str(i)}] for i in range(70)]
    model = CachedBase(Base(), tmp_path)
    assert len(model.generate_many(long + short, 10)) == 75
    assert Base.sizes == [2, 2, 64, 7]
    assert "75 of 75 answers generated" in capsys.readouterr().out


def test_answers_survive_an_interrupted_run(tmp_path):
    class Counting(StubBaseModel):
        name, asked = "m", 0

        def generate_many(self, batch, n, adapter=None):
            type(self).asked += len(batch)
            return super().generate_many(batch, n, adapter)
    batch = [[{"role": "user", "content": str(i)}] for i in range(5)]
    first = CachedBase(Counting(), tmp_path).generate_many(batch[:3], 10)
    with open(tmp_path / "generations.jsonl", "a") as f:
        f.write('\n{"key": "cut of')
    again = CachedBase(Counting(), tmp_path)
    assert again.generate_many(batch, 10)[:3] == first and Counting.asked == 5
    assert CachedBase(Counting(), tmp_path).generate_many(batch, 10) and Counting.asked == 5


def test_code_that_was_cut_off_still_counts_as_code():
    text = "Here is one:\n```rust\nfn main() {\n let mut x = 1; and more code words here"
    assert rule_values(text, ["verbosity", "code_language"]) == {"verbosity": "concise", "code_language": "rust"}


def test_judge_is_told_the_length_only_for_the_length_question(tmp_path):
    seen = []

    class Spy(StubHelper):
        def call(self, prompt, *a):
            seen.append(prompt)
            return super().call(prompt, *a)
    helper = CachedHelper(Spy(), tmp_path)
    judge("Hi", "one two three", {"verbosity": "concise"}, helper)
    judge("Hi", "one two three", {"tone": "casual"}, helper)
    assert "3 words, not counting code" in seen[0] and "not counting code.\n" not in seen[1]


def test_reminder_changes_only_the_request(user):
    cfg, profile, episodes, items, _ = user
    from types import SimpleNamespace
    store = SimpleNamespace(episodes=episodes)
    for condition in ("oracle_profile", "full_history"):
        plain, extra = (build_context(c, items[0], 10, store, profile, StubBaseModel(), cfg).messages("Q")
                        for c in (condition, condition + "_reminder"))
        assert plain[0] == extra[0] and extra[1]["content"] == "Q" + REMINDER and plain[1]["content"] == "Q"


def test_model_comparison_scores_each_way_against_no_memory():
    rows = []
    for q in range(10):
        for condition, score in [("no_memory", 0.4), ("oracle_profile", 0.8), ("oracle_profile_reminder", 0.6)] + (
                [("full_history", 0.6), ("full_history_reminder", 0.5)] if q < 5 else []):
            rows.append({"model": "m", "item_id": str(q), "condition": condition, "adherence": score,
                         "quality": 3.0, "follows_tone": score > 0.5})
    df = pd.DataFrame(rows)
    table = cm.verdicts(df).loc["m"]
    assert table["gain"].to_dict() == {"oracle_profile": 0.4, "oracle_profile_reminder": 0.2,
                                       "full_history": 0.2, "full_history_reminder": 0.1}
    assert table["passes"].to_dict() == {"oracle_profile": True, "oracle_profile_reminder": False,
                                         "full_history": True, "full_history_reminder": False}
    assert table["questions"].to_dict()["full_history"] == 5
    assert cm.preferences(df).loc[("m", "tone"), "oracle_profile"] == 1


def test_same_situation_history_has_nothing_from_other_situations(user):
    cfg, profile, episodes, items, _ = user
    from types import SimpleNamespace
    store = SimpleNamespace(episodes=episodes)
    for item in items[::8]:
        ctx = build_context("same_situation_history", item, 10, store, profile, StubBaseModel(), cfg)
        assert ctx.episodes and {e.situation_true for e in ctx.episodes} == {item.situation}
        assert [e.day for e in ctx.episodes] == sorted(e.day for e in ctx.episodes)
        assert StubBaseModel().count_tokens(ctx.memory) <= cfg.teacher_budget
