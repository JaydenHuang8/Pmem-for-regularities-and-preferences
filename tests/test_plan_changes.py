"""The three changes to the plan that Jayden approved on Dec 22, 2026."""
import pandas as pd

import consolidation
from config import dry_run_config
from data_gen import dry_run_user
from metrics import one_off_application_rate, stale_rate
from run import run_user
from schemas import Episode, EvalItem, PrefDimension, Signal, UserProfile


def coding_ep(eid, day, signals=()):
    return Episode(eid, "u", day, "coding",
                   [{"role": "user", "content": f"Write a function number {day}."}], list(signals))


def test_hybrid_is_evaluated_before_consolidation(tmp_path, monkeypatch):
    monkeypatch.setattr(consolidation, "gating_weights", lambda mode, eps, *a: {e.episode_id: 1.0 for e in eps})
    cfg = dry_run_config(
        output_root=str(tmp_path), n_days=2, checkpoints=(2,),
        conditions=("ours_rep_grader", "ours_rep_grader_pre", "ours_rep_grader_hybrid"))
    profile, _, items = dry_run_user("u")
    df = pd.read_parquet(run_user(cfg, profile, [coding_ep("day1", 1), coding_ep("day2", 2)],
                                  items[:1])).set_index("condition")
    # The hybrid sees today's episode only: day 1 was already consolidated.
    assert list(df.loc["ours_rep_grader_hybrid"].retrieved_episode_ids) == ["day2"]
    assert df.loc["ours_rep_grader_pre"].context_tokens == 0
    assert df.eval_timing.to_dict() == {"ours_rep_grader": "post", "ours_rep_grader_pre": "pre",
                                        "ours_rep_grader_hybrid": "pre"}


def test_one_offs_that_have_not_happened_do_not_count(tmp_path):
    cfg = dry_run_config(output_root=str(tmp_path), n_days=2, checkpoints=(1, 2),
                         conditions=("no_memory",))
    profile, _, _ = dry_run_user("u")
    episodes = [coding_ep("a", 1), coding_ep("b", 2, [Signal("verbosity", "detailed", True)])]
    item = EvalItem("one", "coding", "Write a function.", "one_off", ["verbosity"], "b")
    df = pd.read_parquet(run_user(cfg, profile, episodes, [item]))
    assert len(df) == 2                                   # both rows are kept...
    assert [d for _, d in one_off_application_rate(df).index] == [2]   # ...only day 2 is scored


def test_old_value_is_only_scored_after_the_change(tmp_path):
    cfg = dry_run_config(output_root=str(tmp_path), n_days=2, checkpoints=(1, 2),
                         conditions=("no_memory",))
    profile = UserProfile("u", [PrefDimension("verbosity", ["concise", "detailed"], "concise",
                                              ["coding"], drift=(2, "detailed"))])
    item = EvalItem("dr", "coding", "Write a function.", "drift", ["verbosity"])
    df = pd.read_parquet(run_user(cfg, profile, [coding_ep("a", 1), coding_ep("b", 2)], [item]))
    assert df.set_index("day").follows_old_value.isna().to_dict() == {1: True, 2: False}
    assert [d for _, d in stale_rate(df).index] == [2]
