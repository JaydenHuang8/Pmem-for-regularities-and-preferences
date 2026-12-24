import json
from dataclasses import replace

import pandas as pd
import pytest

import patterns as pt
import report
from config import user_config
from consolidation import gating_weights
from data_gen import generate_user
from eval_gen import make_eval_items
from judge import QUALITY_PROMPT, rate_quality
from llm_clients import CachedHelper, InvalidReply, StoppedEarly, StubHelper, make_generator
from metrics import auroc
from rate_quality import add_ratings
from run import PARTS, run_user
from schemas import SITUATIONS, Episode, Pattern, TrainPrompt, save_user


def ep(eid, day, *said, situation="coding"):
    turns = [{"role": "user", "content": "Write a function."}]
    for x in said:
        turns += [{"role": "assistant", "content": "Here it is."}, {"role": "user", "content": x}]
    return Episode(eid, "u", day, situation, turns)


class Script:
    """Gives prepared answers and remembers the prompts."""

    def __init__(self, *finds, score=0.5):
        self.finds, self.score, self.prompts = list(finds), score, []

    def complete(self, prompt, task, validate, **k):
        self.prompts.append((task, prompt))
        reply = json.dumps({"conversations": self.finds.pop(0)} if task == "patterns" else {"score": self.score})
        validate(reply)
        return reply


def talk(eid, situation, *wishes):
    return {"id": eid, "situation": situation, "wishes": [
        {"quote": q, "pattern": p, "description": d, "opposite_of": o} for q, p, d, o in wishes]}


def test_wishes_become_patterns_that_grow_over_the_days():
    writer = Script([talk("a", "coding", ("in Rust please", "N1", "wants Rust", [])),
                     talk("b", "coding", ("Rust please", "N1", "", []))],
                    [talk("c", "coding", ("use JavaScript", "N1", "wants JavaScript", ["P1"]))])
    nights = pt.find_patterns([ep("a", 1, "in Rust please"), ep("b", 1, "Rust please"), ep("c", 2, "use JavaScript")], writer)
    assert [(p.description, p.count) for p in nights[1]] == [("wants Rust", 2)]
    assert [(p.description, p.count, p.first_day) for p in nights[2]] == [("wants Rust", 2, 1), ("wants JavaScript", 1, 2)]
    assert nights[2][1].opposites == ["P1"]
    grades = [p for task, p in writer.prompts if task == "grade"]
    # Night 2 grades Rust again too, because its opposite showed up. Each sees the other.
    assert len(grades) == 3 and all("wants Rust" in g and "wants JavaScript" in g for g in grades[1:])
    assert "wants JavaScript" not in writer.prompts[0][1] + writer.prompts[1][1]    # nothing from the future


def test_a_one_off_in_another_kind_of_task_gets_its_own_pattern():
    """Relaxed is a habit in chats and formal is one in emails. A relaxed email must not count as the chat habit."""
    writer = Script([talk("a", "casual_chat", ("relax a bit", "N1", "wants a relaxed tone", [])),
                     talk("b", "work_email", ("more formal", "N2", "wants a formal tone", []))],
                    [talk("c", "work_email", ("make it relaxed", "P1", "", ["P2"]))])
    eps = [ep("a", 1, "relax a bit", situation="casual_chat"), ep("b", 1, "more formal", situation="work_email"),
           ep("c", 2, "make it relaxed", situation="work_email")]
    last = pt.find_patterns(eps, writer)[2]
    assert [(p.description, p.episode_ids) for p in last] == [
        ("wants a relaxed tone", ["a"]), ("wants a formal tone", ["b"]), ("wants a relaxed tone (work_email)", ["c"])]


@pytest.mark.parametrize("bad", [
    [talk("a", "coding")],                                                          # b is missing
    [talk("a", "cooking"), talk("b", "coding")],
    [talk("a", "coding", ("in Rust please", "P9", "", [])), talk("b", "coding")],   # unknown pattern
    [talk("a", "coding", ("in Rust please", "N1", "", [])), talk("b", "coding")],   # new, but not described
    [talk("a", "coding", ("I always like haikus", "N1", "wants haikus", [])), talk("b", "coding")],  # invented words
    [talk("a", "coding", ("in Rust please", "N1", "wants Rust", ["P7"])), talk("b", "coding")]])
def test_bad_replies_are_refused(bad):
    with pytest.raises(ValueError):
        pt.read_wishes(json.dumps({"conversations": bad}), [], [ep("a", 1, "in Rust please"), ep("b", 1)])


def test_prompts_hide_the_answer_key_and_the_kinds_of_preferences():
    for text in (pt.FIND, pt.GRADE):
        for word in ("verbosity", "tone", "format", "bullet", "formal", "language", "concise", "length", "example first"):
            assert word not in text.lower(), word
    assert "answer key" not in pt.GRADE and "just this once" in pt.GRADE
    e = ep("a", 1, "in Rust please")
    e.signals = [type("S", (), {"value": "SECRET"})()]
    writer = Script([talk("a", "coding", ("in Rust please", "N1", "wants Rust", []))])
    pt.find_patterns([e], writer)
    assert "SECRET" not in str(writer.prompts)


def pattern(name, ids, score, situation="coding"):
    return Pattern(name, "wants " + name, [{"episode_id": i, "day": 1, "situation": situation, "quote": "q"} for i in ids], score=score)


def test_weights_follow_the_worst_pattern():
    cfg, eps = user_config("dev0"), [ep(x, 1) for x in "abcd"]
    ps = [pattern("habit", "abc", 0.9), pattern("once", "c", 0.1)]
    assert gating_weights("all", eps, ps, cfg) == dict.fromkeys("abcd", 1.0)
    rep = gating_weights("rep", eps, ps, cfg)
    assert rep["a"] == 1 and rep["c"] == pytest.approx(1 / 3) and rep["d"] == 0.1
    graded = gating_weights("rep_grader", eps, ps, cfg)
    assert graded["a"] == pytest.approx(0.9) and graded["c"] == pytest.approx(0.1 / 3) and graded["d"] == 0.1
    assert gating_weights("rep_grader", eps, ps, cfg, rule=max)["c"] == pytest.approx(0.9)      # the plan's flaw
    with pytest.raises(ValueError):
        gating_weights("typo", eps, ps, cfg)


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("m5")
    cfg = user_config("dev0", use_stubs=True, output_root=str(tmp / "out"), data_root=str(tmp / "data"))
    writer, checker = make_generator(cfg)
    profile, written = generate_user(cfg, writer, checker)
    episodes = [w.episode for w in written]
    items = make_eval_items(cfg, profile, episodes, writer)
    save_user(cfg.data_dir, profile, episodes)
    nights = pt.find_patterns(episodes, writer)
    pt.save_patterns(cfg, episodes, nights)
    labels = pt.label(nights[10], profile, episodes, checker)
    (cfg.data_dir / "patterns_labels.json").write_text(json.dumps(labels))
    pool = [TrainPrompt(f"train_{s}_{i}", s, f"Request {i} about {s}.") for s in SITUATIONS for i in range(20)]
    return cfg, profile, episodes, items, pool, nights


def fresh(episodes):
    return [replace(e, consolidated=False, situation_pred=None) for e in episodes]


def test_patterns_are_saved_and_checked(world):
    cfg, _, episodes, _, _, nights = world
    assert pt.load_patterns(cfg, episodes) == nights and list(nights) == list(range(1, 11))
    assert all(e["day"] <= d for d, ps in nights.items() for p in ps for e in p.evidence)
    with pytest.raises(ValueError, match="other conversations"):
        pt.load_patterns(cfg, episodes[:-1])
    with pytest.raises(FileNotFoundError, match="patterns.py"):
        pt.load_patterns(replace(cfg, run_name="nobody"), episodes)


def test_review_shows_whether_the_filter_works(world):
    cfg, _, episodes, _, _, _ = world
    table = report.pattern_table(cfg=cfg)
    assert {"stable", "one_off"} <= set(table["really"])
    grader = report.grader(cfg=cfg)
    assert 0 <= grader["AUROC"] <= 1 and grader["one-offs"] > 0
    weights = report.weights(cfg=cfg)
    assert len(weights) == 60 and (weights["one-off"] != "").sum() == sum(
        any(s.is_one_off for s in e.signals) for e in episodes)
    summary = report.weight_summary(cfg=cfg)
    assert summary.loc["with a one-off", "last night"] < summary.loc["all others", "last night"]
    assert "AUROC" in report.pattern_review(cfg)


@pytest.fixture(scope="module")
def runs(world):
    cfg, profile, episodes, items, pool, nights = world
    for part, steps in (("baselines", 100), ("ours_all", 100), ("ours_rep_grader", 100), ("ours_rep_grader", 30)):
        c = replace(cfg, conditions=PARTS[part], train_steps=steps)
        run_user(c, profile, fresh(episodes), items, part + ("_train_steps_30" if steps == 30 else ""), pool, nights)
    return cfg


def test_filtered_adapter_and_hybrid(world, runs):
    df = report.load("dev0", "ours_rep_grader", cfg=runs)
    assert df.groupby("condition").size().to_dict() == dict.fromkeys(PARTS["ours_rep_grader"], 198)
    hybrid, alone = df[df.condition == "ours_rep_grader_hybrid"], df[df.condition != "ours_rep_grader_hybrid"]
    day_of = {e.episode_id: e.day for e in world[2]}
    assert all(day_of[i] == r.day for r in hybrid.itertuples() for i in r.retrieved_episode_ids)    # today's only
    assert (alone.context_tokens == 0).all() and set(df.adapter) == {"rep_grader"}
    assert set(df[df.eval_timing == "pre"].condition) == {"ours_rep_grader_pre", "ours_rep_grader_hybrid"}


def test_the_filter_shows_the_teacher_less(runs):
    filtered = report.training_examples(part="ours_rep_grader", cfg=runs)
    everything = report.training_examples(part="ours_all", cfg=runs)
    assert list(filtered.prompt) == list(everything.prompt)         # the same requests for both
    assert all(set(a) <= set(b) for a, b in zip(filtered.teacher_saw, everything.teacher_saw))
    assert 0 < filtered.teacher_saw.map(len).sum() < everything.teacher_saw.map(len).sum()
    weight = report.nights(part="ours_rep_grader", cfg=runs)["mean_weight"]
    assert weight.iloc[0] < weight.iloc[-1] < 1


def test_tables_keep_different_settings_apart(runs):
    df = report.load("dev0", "baselines", "ours_all", "ours_rep_grader", "ours_rep_grader_train_steps_30", cfg=runs)
    table = report.scores(df)
    assert "ours_rep_grader [train_steps_30]" in table.index and "quality, ignoring cut-offs" in table.columns
    assert list(table.index)[-1].startswith("ours_rep_grader_hybrid")
    assert "ours_rep_grader - ours_all" in report.comparisons(df).index
    assert "ours_rep_grader - no_memory" in report.comparisons(df, "train_steps_30").index
    assert len(report.adapter_checks(df, "ours_rep_grader [train_steps_30]")) == 4


def test_new_rating_is_added_once_and_the_old_one_stays(runs, capsys):
    path = runs.out_dir / "baselines" / "results.parquet"
    before = pd.read_parquet(path)
    before.drop(columns=report.NEW_QUALITY).to_parquet(path)
    add_ratings(runs)
    after = pd.read_parquet(path)
    pd.testing.assert_frame_equal(after[before.columns], before)
    assert "baselines: rated" in capsys.readouterr().out
    add_ratings(runs)
    assert "rated" not in capsys.readouterr().out


def test_rating_ignores_cut_offs_and_refuses_bad_numbers(tmp_path):
    assert "Don't lower the rating" in QUALITY_PROMPT

    class Bad(StubHelper):
        def call(self, *a):
            return '{"reason": "x", "quality_1to5": 9}', {}
    assert rate_quality("q", "a", CachedHelper(Bad(), tmp_path)) is None


def test_an_overlong_reply_is_asked_for_again(tmp_path):
    """On Dec 23, one reply that ran into max_tokens stopped a whole Colab run."""
    class Rambles(StubHelper):
        left = 2

        def call(self, prompt, task, n):
            if self.left:
                self.left -= 1
                raise StoppedEarly("ran into max_tokens", '{"reason": "well', {"input_tokens": 5, "output_tokens": 9})
            return super().call(prompt, task, n)
    helper = CachedHelper(Rambles(), tmp_path)
    assert rate_quality("q", "a", helper) == 3 and helper.misses == 3 and helper.tokens == [10, 18]
    assert rate_quality("q", "a", helper) == 3 and helper.hits == 1         # only the good reply was saved
    Rambles.left = 9
    always = CachedHelper(Rambles(), tmp_path / "other")
    assert rate_quality("q", "b", always) is None                           # gives up on this one, without stopping
    with pytest.raises(InvalidReply):
        always.complete("p", task="judge")


def test_a_missing_rating_does_not_break_the_tables(runs):
    df = report.load("dev0", "baselines", "ours_all", cfg=runs)
    df.loc[df.index[df.day == 10][0], report.NEW_QUALITY] = None
    assert len(report.adapter_checks(df)) == 4 and report.scores(df).notna().all().all()


def test_auroc():
    assert auroc([0.9, 0.8, 0.1], [1, 1, 0]) == 1 and auroc([0.1, 0.9], [1, 0]) == 0
    assert auroc([0.5, 0.5], [1, 0]) == 0.5
