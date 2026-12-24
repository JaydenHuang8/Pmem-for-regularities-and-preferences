import json

import pandas as pd
import pytest

import report
from conditions import ADAPTER_FOR, build_context
from config import SCALES, TEST_USERS, Config, user_config
from data_gen import generate_user
from eval_gen import make_eval_items
from llm_clients import make_generator
from run import first_standard, run_user
from text_profile import update_profile


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("m3")
    baselines = tuple(c for c in Config.conditions if c not in ADAPTER_FOR)
    cfg = user_config("dev0", use_stubs=True, output_root=str(tmp), data_root=str(tmp / "data"),
                      conditions=baselines)
    writer, checker = make_generator(cfg)
    profile, written = generate_user(cfg, writer, checker)
    episodes = [w.episode for w in written]
    items = make_eval_items(cfg, profile, episodes, writer)
    path = run_user(cfg, profile, episodes, items, "baselines")
    return cfg, episodes, items, pd.read_parquet(path)


def test_baselines_run_on_every_test_day(result):
    cfg, _, _, df = result
    counts = df.groupby(["condition", "day"]).size()
    assert len(cfg.conditions) == 8 and cfg.checkpoints == (4, 7, 10)
    for c in cfg.conditions:
        expected = {10: 20} if c == "full_history" else {4: 66, 7: 66, 10: 66}
        assert counts[c].to_dict() == expected, c


def test_nothing_from_the_future_is_used(result):
    _, episodes, _, df = result
    day_of = {e.episode_id: e.day for e in episodes}
    for r in df.itertuples():
        assert all(day_of[i] <= r.day for i in r.retrieved_episode_ids)


def test_retrieval_filter_uses_the_tags(result):
    _, _, _, df = result
    filtered = df[df.condition == "retrieval"]
    assert all(set(r.retrieved_situations) <= {r.query_tag} for r in filtered.itertuples())
    mixed = df[df.condition == "retrieval_unfiltered"]
    assert any(len(set(r.retrieved_situations)) > 1 for r in mixed.itertuples())


def test_perfect_filter_leaves_out_exactly_the_one_offs(result):
    _, episodes, _, df = result
    one_off = {e.episode_id for e in episodes if any(s.is_one_off for s in e.signals)}
    last = df[df.day == 10].set_index(["condition", "item_id"]).retrieved_episode_ids
    dropped = set()
    for item in df.item_id.unique():
        all_, kept = set(last["same_situation_history", item]), set(last["same_situation_no_one_offs", item])
        assert kept == all_ - one_off
        dropped |= all_ - kept
    assert dropped == one_off


def test_profile_is_updated_every_night(result):
    cfg, _, _, df = result
    profiles = json.loads((cfg.out_dir / "baselines" / "text_profiles.json").read_text())
    assert list(profiles) == [str(d) for d in range(1, 11)] and len(set(profiles.values())) > 5
    assert (df[df.condition == "text_profile"].context_tokens > 0).all()


def test_profile_writer_sees_the_old_profile_and_only_the_conversations(result):
    cfg, episodes, _, _ = result
    seen = []

    class Writer:
        def complete(self, prompt, validate, **k):
            seen.append(prompt)
            validate("Likes short answers.")
            with pytest.raises(ValueError):
                validate("word " * 200)
            return "Likes short answers."
    assert update_profile("OLD PROFILE", episodes[:2], Writer()) == "Likes short answers."
    assert "OLD PROFILE" in seen[0] and "one_off" not in seen[0] and "signals" not in seen[0]
    assert update_profile("same", [], Writer()) == "same" and len(seen) == 1


def test_tables(result):
    cfg, _, _, df = result
    table = report.scores(df)
    assert list(table.columns[:3]) == ["day 4", "day 7", "day 10"] and "full_history" not in table.index
    assert table.loc["no_memory", "memory tokens per prompt"] == 0
    assert "retrieval - retrieval_unfiltered" in report.comparisons(df).index
    assert "full_history" in report.ceilings(df).index
    assert set(report.by_preference(df).columns) == {"verbosity", "code_language", "structure", "format", "tone"}
    assert len(report.by_situation(df).columns) == 5 and len(report.mistakes(df)) == 7
    assert set(report.tagging(df, cfg=cfg).index) == {"conversations", "test questions"}


def test_quick_and_full_scale():
    quick, full = user_config("dev0"), user_config("dev0", scale="full")
    assert (quick.checkpoints, quick.train_steps, TEST_USERS["quick"]) == ((4, 7, 10), 100, ("test1", "test2", "test3"))
    assert (full.checkpoints, full.train_steps, len(TEST_USERS["full"])) == ((2, 4, 6, 8, 10), 150, 4)
    assert set(full.conditions) - set(quick.conditions) == {"ours_rep", "ours_rep_grader_oracletag"}
    assert set(SCALES) == set(TEST_USERS)


def test_first_standard_questions(result):
    items = first_standard(result[2], 4)
    assert len(items) == 20 and {i.probe_type for i in items} == {"standard"}
    assert first_standard(result[2], None) == result[2]
