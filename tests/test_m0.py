import pandas as pd
import pytest

from conditions import build_context, fit_history
from config import dry_run_config
from data_gen import dry_run_user
from judge import parse
from llm_clients import CachedHelper, ClaudeHelper, StubBaseModel, StubHelper
from run import run_user
from schemas import Episode, PrefDimension
from store import EpisodeStore, StubEmbedder


def make_store(tmp_path, episodes):
    store = EpisodeStore(StubEmbedder(), CachedHelper(StubHelper(), tmp_path))
    for e in episodes:
        store.add(e)
    return store


def ep(eid, day, text, situation="coding"):
    return Episode(eid, "u", day, situation, [{"role": "user", "content": text}])


def test_dry_run_writes_complete_results(tmp_path):
    cfg = dry_run_config(output_root=str(tmp_path))
    data = dry_run_user(cfg.user_id)
    df = pd.read_parquet(run_user(cfg, *data))
    assert len(df) == len(cfg.conditions) * 3
    assert df.groupby("condition").size().eq(3).all()
    assert (df[df.condition == "no_memory"].context_tokens == 0).all()
    assert (df[df.condition == "ours_all"].context_tokens == 0).all()
    assert (df[df.condition == "ours_all"].adapter == "all").all()
    assert (df[df.condition == "full_history"].context_tokens > 0).all()
    assert df[df.probe_type == "one_off"].follows_one_off.notna().all()
    assert df[df.probe_type == "standard"].follows_one_off.isna().all()
    assert all(e.consolidated for e in data[1])
    assert len(pd.read_parquet(cfg.out_dir / "consolidation_log.parquet")) == 1


def test_rerun_is_identical_and_fully_cached(tmp_path, capsys):
    cfg = dry_run_config(output_root=str(tmp_path))
    first = pd.read_parquet(run_user(cfg, *dry_run_user("u")))
    capsys.readouterr()
    second = pd.read_parquet(run_user(cfg, *dry_run_user("u")))
    pd.testing.assert_frame_equal(first, second)
    assert "0 new calls" in capsys.readouterr().out


def test_bad_replies_are_retried_and_never_cached(tmp_path):
    class Flaky(StubHelper):
        replies = ["bad", "good"]

        def call(self, *a):
            return self.replies.pop(0), {}

    def check(r):
        if r == "bad":
            raise ValueError("bad")

    helper = CachedHelper(Flaky(), tmp_path)
    assert helper.complete("p", "t", validate=check) == "good"
    assert helper.complete("p", "t", validate=check) == "good"
    assert (helper.misses, helper.hits) == (2, 1)


def test_filter_blocks_wrong_situation(tmp_path):
    store = make_store(tmp_path, [ep("code", 1, "write a function to sort"),
                                  ep("mail", 1, "write an email to sort it out")])
    q = "write a function"
    assert [e.episode_id for e in store.retrieve(q, 3)] == ["code"]
    assert len(store.retrieve(q, 3, filtered=False)) == 2


def test_near_ties_prefer_newer(tmp_path):
    store = make_store(tmp_path, [ep("old", 1, "write a function"), ep("new", 5, "write a function")])
    assert store.retrieve("write a function", 1)[0].episode_id == "new"


def test_full_history_drops_oldest_first():
    eps = [ep(f"e{d}", d, "word " * 50) for d in (3, 1, 2)]
    kept, dropped = fit_history(eps, StubBaseModel(), 130)
    assert [e.day for e in kept] == [2, 3] and dropped == 1


def test_answer_key_never_enters_the_prompt(tmp_path):
    cfg = dry_run_config(output_root=str(tmp_path))
    profile, episodes, items = dry_run_user("u")
    for e in episodes:
        e.signals[0].value = "SECRET"
    store = make_store(tmp_path, episodes)
    for condition in cfg.conditions:
        ctx = build_context(condition, items[0], 1, store, profile, StubBaseModel(), cfg)
        assert "SECRET" not in str(ctx.messages(items[0].prompt))


def test_drift_and_conditional_values():
    d = PrefDimension("v", ["a", "b"], "a", ["coding"], drift=(6, "b"))
    assert [d.value_at(5, "coding"), d.value_at(6, "coding"), d.value_at(6, "planning")] == ["a", "b", None]
    c = PrefDimension("t", ["f", "c"], None, ["work_email", "casual_chat"], conditional=True,
                      value_by_situation={"work_email": "f", "casual_chat": "c"})
    assert (c.value_at(1, "work_email"), c.value_at(1, "casual_chat")) == ("f", "c")


@pytest.mark.parametrize("raw", [
    "no json", "{}", '{"dims": {"tone": {"value": "polite"}}, "quality_1to5": 3}',
    '{"dims": {"tone": {"value": "formal"}}, "quality_1to5": 9}'])
def test_judge_rejects_malformed(raw):
    with pytest.raises(ValueError):
        parse(raw, ["tone"])


def test_claude_requests_never_send_temperature():
    for m in ("claude-haiku-5-5", "claude-sonnet-5-6"):
        assert "temperature" not in ClaudeHelper(m).params(100)
