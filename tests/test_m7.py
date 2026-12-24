import hashlib
import json
from dataclasses import replace

import pandas as pd
import pytest

import catalog
import conditions
import final_report as final
import judge
import patterns
import store
import text_profile
from config import TEST_USERS, user_config
from data_gen import generate_user
from eval_gen import make_eval_items
from llm_clients import CachedHelper, StubHelper, make_generator
from run import PARTS, already_there, run_user
from schemas import SITUATIONS, Episode, TrainPrompt, save_items, save_user


def test_settings_and_prompts_are_frozen():
    """Frozen on Dec 24, 2026, before any test user ran. If this fails, undo the change, or say in the report
    that the test users no longer count as untouched."""
    cfg = user_config("test1").to_dict()
    frozen = dict(
        base_model="Qwen/Qwen3-4B-Instruct-2507", embed_model="BAAI/bge-small-en-v1.5", generator_model="claude-sonnet-5-6",
        judge_model="claude-haiku-5-5", checkpoints=(4, 7, 10), max_new_tokens=600, full_history_days=(10,),
        full_history_per_situation=4, profile_max_words=150, gate_full_count=3, gate_no_pattern=0.1, train_examples=80,
        replay_share=0.3, anchor_share=0.2, teacher_max_tokens=600, teacher_temperature=0.7, train_steps=30, train_batch=8,
        learning_rate=1e-4, lora_rank=16, lora_alpha=32, lora_dropout=0.05, context_limit=32768, context_reserve=1000,
        retrieval_k=3, episode_max_tokens=400, near_tie_cos=0.02, hybrid_k=2, teacher_budget=6000)
    assert {k: cfg[k] for k in frozen} == frozen
    texts = {"find": patterns.FIND, "grade": patterns.GRADE, "judge": judge.PROMPT, "quality": judge.QUALITY_PROMPT,
             "profile": text_profile.PROMPT, "tag": store.TAG_PROMPT, "history": conditions.HISTORY_INTRO + conditions.SYSTEM,
             "anchors": json.dumps(catalog.ANCHORS), "definitions": json.dumps(catalog.JUDGE) + catalog.JUDGE_NOTES}
    assert {k: hashlib.sha256(t.encode()).hexdigest()[:12] for k, t in texts.items()} == {
        "find": "92e216bed8e5", "grade": "107ad82b9d2c", "judge": "d35ce5760a85", "quality": "34d4d55d8aad",
        "profile": "edacaf62ccc7", "tag": "da6e0d9f35da", "history": "5962ead2f12b", "anchors": "b940e32eeb1d",
        "definitions": "d751a4ff5f8e"}
    assert final.MARGIN == 0.05 and [t[1:3] for t in final.TESTS] == [
        ("ours_rep_grader", "text_profile"), ("ours_rep_grader", "ours_all"), ("ours_rep_grader", "ours_all"),
        ("retrieval", "retrieval_unfiltered")]


@pytest.mark.parametrize("rule, low, high, expected", [
    ("above", 0.01, 0.1, "yes"), ("above", -0.01, 0.1, "unclear"), ("above", -0.2, -0.1, "no, the opposite"),
    ("below", -0.2, -0.1, "yes"), ("below", -0.2, 0.1, "unclear"), ("below", 0.1, 0.2, "no, the opposite"),
    ("not worse", 0.01, 0.1, "yes, better"), ("not worse", -0.04, 0.1, "yes, within 0.05"),
    ("not worse", -0.06, 0.1, "unclear"), ("not worse", -0.2, -0.1, "no, worse")])
def test_verdicts(rule, low, high, expected):
    assert final.verdict(rule, low, high) == expected


def rows(values: dict[str, tuple[list, list]]) -> pd.DataFrame:
    """{user: (scores of a, scores of b)}"""
    return pd.DataFrame([{"user_id": u, "question": f"{u}/{i}", "condition": c, "day": 10, "probe_type": "standard", "adherence": x}
                         for u, pair in values.items() for c, xs in zip("ab", pair) for i, x in enumerate(xs)])


def test_every_user_counts_the_same():
    df = rows({"u1": ([1, 1, 1, 1], [0, 0, 0, 0]), "u2": ([0], [0])})     # u1 has more questions, not more weight
    d = final.difference(df, "a", "b")
    assert d["difference"] == 0.5 and d["users"] == {"u1": 1.0, "u2": 0.0} and d["low"] == d["high"] == 0.5
    same = rows({"u1": ([1, 0], [1, 0])})
    assert final.difference(same, "a", "b")["difference"] == 0


@pytest.fixture(scope="module")
def world(tmp_path_factory):
    tmp, cfgs = tmp_path_factory.mktemp("m7"), []
    for user in TEST_USERS["quick"]:
        cfg = user_config(user, use_stubs=True, output_root=str(tmp / "out"), data_root=str(tmp / "data"))
        writer, checker = make_generator(cfg)
        profile, written = generate_user(cfg, writer, checker)
        episodes = [w.episode for w in written]
        items = make_eval_items(cfg, profile, episodes, writer)
        pool = [TrainPrompt(f"train_{s}_{i}", s, f"Request {i} about {s}.") for s in SITUATIONS for i in range(20)]
        save_user(cfg.data_dir, profile, episodes)
        save_items(cfg.data_dir / "eval_items.jsonl", items)
        nights = patterns.find_patterns(episodes, writer)
        patterns.save_patterns(cfg, episodes, nights)
        (cfg.data_dir / "patterns_labels.json").write_text(json.dumps(patterns.label(nights[10], profile, episodes, checker)))
        for part in final.PARTS:
            run_user(replace(cfg, conditions=PARTS[part]), profile,
                     [replace(e, consolidated=False, situation_pred=None) for e in episodes], items, part, pool, nights)
        cfgs.append(cfg)
    return cfgs


def test_tables(world):
    df = final.load(world)
    assert df.user_id.nunique() == 3 and df.question.nunique() == 3 * 66
    h = final.hypotheses(df)
    assert list(h["questions"]) == [198, 54, 120, 198] and {"test1", "test2", "test3"} <= set(h.columns)
    assert "±" in final.scores(df).loc["Adapter with filter", "day 10"] and "Full history" not in final.scores(df).index
    assert len(final.by_user(df).columns) == 3 and "Full history" in final.ceilings(df).index
    assert list(final.kinds(df).columns) == list(final.KINDS.values()) and final.kinds(df).notna().all().all()
    assert len(final.limits(df).columns) == 4 and len(final.patterns(world)) == 3 and len(final.cost(world)) == 6


def test_the_changed_preference_is_found_for_each_user(world):
    """It differs between users: format, format and structure for test1 to test3."""
    df = final.load(world)
    long = final.by_kind(df).set_index(["user", "condition", "day", "kind"])["followed"]
    for user in ("test1", "test2", "test3"):
        r = df[(df.user_id == user) & (df.condition == "no_memory") & (df.day == 10) & (df.probe_type != "one_off")]
        dim = next(iter(r[r.probe_type == "drift"].target_dims))[0]
        assert long[user, "no_memory", 10, "changed"] == pytest.approx(r[f"follows_{dim}"].dropna().astype(float).mean())


def test_report_and_figures(world):
    pytest.importorskip("matplotlib")
    path = final.write(world)
    text = path.read_text(encoding="utf-8")
    assert "H2a" in text and "fixed beforehand" in text and "nan" not in text.lower().replace("finance", "")
    for name in ("days", "tokens", "hypotheses", "grader"):
        assert (path.parent / "figures" / f"{name}.png").stat().st_size > 5000 and f"figures/{name}.png" in text
    assert (path.parent / "report_examples.md").read_text(encoding="utf-8").count("**Request:**") == 5


def test_hand_written_conclusions_survive_a_new_report(world):
    pytest.importorskip("matplotlib")
    path = final.write(world)
    assert "## Conclusions" not in path.read_text(encoding="utf-8")
    text = path.read_text(encoding="utf-8")
    path.write_text(text.replace("## The three hypotheses", "## Conclusions\n\nIt works.\n\n### Limits\n\nThree users.\n\n"
                                 "## The three hypotheses", 1), encoding="utf-8")
    once = path.read_text(encoding="utf-8")
    assert final.write(world).read_text(encoding="utf-8") == once and once.count("### Limits") == 1


def test_finished_parts_are_skipped_and_never_replaced_silently(world):
    cfg = replace(world[0], conditions=PARTS["ours_all"])
    assert already_there(cfg, "ours_all") == "already finished"
    assert "train_steps" in already_there(replace(cfg, train_steps=100), "ours_all")
    assert already_there(cfg, "something_new") == ""


def test_a_profile_that_stays_too_long_is_shortened(tmp_path):
    """On Dec 24, a profile of 172 words, three times in a row, stopped a test user's baselines."""
    class LongWriter(StubHelper):
        prompts = []

        def call(self, prompt, task, n):
            self.prompts.append(prompt)
            return ("Likes short answers." if "Shorten it" in prompt else "word " * 172), {}
    writer = CachedHelper(LongWriter(), tmp_path)
    episode = Episode("a", "u", 1, "coding", [{"role": "user", "content": "Write a function."}])
    assert text_profile.update_profile("", [episode], writer) == "Likes short answers."
    first, last = LongWriter.prompts[0], LongWriter.prompts[-1]
    assert LongWriter.prompts == [first] * 8 + [last] and "has 172 words" in last and "word word" in last
    assert text_profile.update_profile("", [episode], CachedHelper(StubHelper(), tmp_path / "b")).startswith("Stub profile")
