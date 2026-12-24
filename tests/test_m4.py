import json
from collections import Counter
from dataclasses import replace

import pandas as pd
import pytest

import report
from catalog import ANCHORS
from conditions import SYSTEM
from config import user_config
from consolidation import ask_teacher, gating_weights, pick_requests
from data_gen import generate_user
from eval_gen import make_eval_items, overlaps
from llm_clients import CachedBase, CachedHelper, StubBaseModel, StubHelper, make_generator
from run import PARTS, parse_settings, run_user
from schemas import SITUATIONS, EvalItem, TrainPrompt, load_items
from store import EpisodeStore, StubEmbedder


@pytest.fixture(scope="module")
def user(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("m4")
    cfg = user_config("dev0", use_stubs=True, output_root=str(tmp), data_root=str(tmp / "data"),
                      conditions=PARTS["ours_all"])
    writer, checker = make_generator(cfg)
    profile, written = generate_user(cfg, writer, checker)
    episodes = [w.episode for w in written]
    items = make_eval_items(cfg, profile, episodes, writer)
    pool = [TrainPrompt(f"train_{s}_{i}", s, f"Request {i} about {s}.") for s in SITUATIONS for i in range(20)]
    return cfg, profile, episodes, items, pool


def fresh(episodes):
    """run_user marks episodes as consolidated, so every run needs its own copies."""
    return [type(e)(**{**vars(e), "consolidated": False, "situation_pred": None}) for e in episodes]


def store_until(user, day):
    cfg, _, episodes, _, _ = user
    store = EpisodeStore(StubEmbedder(), CachedHelper(StubHelper(), cfg.cache_dir))
    for e in fresh(episodes):
        if e.day <= day:
            store.add(e)
            e.consolidated = e.day < day
    return store


@pytest.fixture(scope="module")
def result(user):
    cfg, profile, episodes, items, pool = user
    run_user(cfg, profile, fresh(episodes), items, "ours_all", pool)
    return report.load(cfg=cfg, *("dev0", "ours_all")), report.training_examples(cfg=cfg), report.nights(cfg=cfg)


def test_every_night_trains_and_every_test_day_is_tested(user, result):
    df, examples, nights = result
    assert list(nights.index) == list(range(1, 11)) and (nights.n_examples == 80).all()
    assert df.groupby("day").size().to_dict() == {4: 66, 7: 66, 10: 66}
    assert (df.adapter == "all").all() and (df.context_tokens == 0).all()   # no history in the prompt
    assert (examples.groupby("day").size() == 80).all()


def test_the_mix_of_new_replay_and_anchor(user):
    cfg, _, _, _, pool = user
    first = Counter(r["kind"] for r in pick_requests(1, store_until(user, 1), pool, set(), cfg))
    later_store = store_until(user, 5)
    later = pick_requests(5, later_store, pool, set(), cfg)
    assert first == {"new": 64, "anchor": 16}               # nothing to replay on day 1
    assert Counter(r["kind"] for r in later) == {"new": 40, "replay": 24, "anchor": 16}
    assert len({r["name"] for r in later}) == 80            # nothing twice in one night
    today = {e.situation_pred for e in later_store.buffer}
    assert {r["situation"] for r in later if r["kind"] == "new"} <= today
    assert {e.episode_id for e in later_store.buffer} <= {r["name"] for r in later}
    earlier = {e.situation_pred for e in later_store.episodes if e.consolidated}
    assert {r["situation"] for r in later if r["kind"] == "replay"} == earlier


def test_teacher_sees_only_past_conversations_from_the_same_situation(user, result):
    _, _, episodes, _, _ = user
    _, examples, _ = result
    day_of = {e.episode_id: e.day for e in episodes}
    for e in examples.itertuples():
        assert all(day_of[i] <= e.day for i in e.teacher_saw)
        assert [day_of[i] for i in e.teacher_saw] == sorted(day_of[i] for i in e.teacher_saw)   # oldest first
    assert not any(examples[examples.kind == "anchor"].teacher_saw)
    store = store_until(user, 10)
    tag = {e.episode_id: e.situation_pred for e in store.episodes}
    assert all({tag[i] for i in e.teacher_saw} <= {e.situation} for e in examples.itertuples())


def test_student_never_sees_history_or_the_answer_key(user):
    cfg, _, episodes, _, pool = user
    seen = []

    class Spy(StubBaseModel):
        def sample_many(self, batch, *a):
            seen.extend(("teacher", m) for m in batch)
            return super().sample_many(batch, *a)

        def train_adapter(self, adapter, examples, cfg, seed):
            seen.extend(("student", m) for m, _, _ in examples)
            return super().train_adapter(adapter, examples, cfg, seed)
    from consolidation import consolidate
    store = store_until(user, 7)
    for e in store.episodes:
        for s in e.signals:
            s.value += "SECRET"
    consolidate(7, store, Spy(), ["all"], pool, set(), cfg)
    student = [m for who, m in seen if who == "student"]
    teacher = [m for who, m in seen if who == "teacher"]
    assert len(student) == len(teacher) == 80 and "SECRET" not in str(seen)
    assert all(m[0]["content"] == SYSTEM and len(m) == 2 for m in student)
    assert sum("Past conversation" in m[0]["content"] for m in teacher) == 64
    assert [m[1] for m in student] == [m[1] for m in teacher]       # the same request for both
    for e in episodes:
        for s in e.signals:
            s.value = s.value.replace("SECRET", "")


def test_weights_decide_how_often_the_teacher_sees_a_conversation(user):
    cfg, _, _, _, pool = user
    store = store_until(user, 10)
    requests = pick_requests(10, store, pool, set(), cfg)

    def shown(weight):
        rows = ask_teacher(10, requests, {e.episode_id: weight for e in store.episodes}, store, StubBaseModel(), cfg)
        return [set(r["teacher_saw"]) for r in rows]
    everything, some, nothing = shown(1.0), shown(0.3), shown(0.0)
    assert not any(nothing) and all(a <= b for a, b in zip(some, everything))
    assert 0.2 < sum(map(len, some)) / sum(map(len, everything)) < 0.4
    assert shown(0.3) == some                                       # the same draws every time
    assert set(gating_weights("all", store.episodes, [], cfg).values()) == {1.0}


def test_blocked_requests_are_never_trained_on(user):
    cfg, _, _, _, pool = user
    store = store_until(user, 3)
    blocked = {pool[0].prompt_id, store.buffer[0].episode_id, store.episodes[0].episode_id}
    for day in range(3, 8):
        assert not blocked & {r["name"] for r in pick_requests(day, store, pool, blocked, cfg)}


def test_a_stopped_run_continues_at_the_last_test_day(user, result, capsys):
    cfg, profile, episodes, items, pool = user
    full, _, _ = result
    adapters = cfg.out_dir / "adapters" / "ours_all"
    assert sorted(p.name for p in adapters.iterdir()) == ["day_04", "day_07", "day_10"]
    (adapters / "day_10" / "state.json").unlink()           # as if the session died during day 10
    run_user(cfg, profile, fresh(episodes), items, "ours_all", pool)
    printed = capsys.readouterr().out
    assert "Continuing after day 7" in printed and "Night 8" in printed and "Night 7" not in printed
    pd.testing.assert_frame_equal(report.load("dev0", "ours_all", cfg=cfg), full)
    assert json.loads((adapters / "day_10" / "all.json").read_text()) == 10     # ten nights in one adapter


def test_other_settings_start_from_scratch(user, result, capsys):
    cfg, profile, episodes, items, pool = user
    other = replace(cfg, train_steps=50, n_days=4, checkpoints=(4,))
    run_user(other, profile, fresh(episodes), items, "ours_all", pool)
    assert "Continuing" not in capsys.readouterr().out


def test_settings_from_the_command_line():
    assert parse_settings(["train_steps=50", "learning_rate=2e-4"]) == {"train_steps": 50, "learning_rate": 2e-4}
    with pytest.raises(AttributeError):
        parse_settings(["typo=1"])
    with pytest.raises(ValueError):
        parse_settings(["checkpoints=4"])


def test_checks_and_tables(user, result):
    df, examples, _ = result
    fake = df.assign(condition="no_memory", adherence=df.adherence - 0.2, quality=df.quality + 0.1)
    both = pd.concat([df, fake], ignore_index=True)
    checks = report.adapter_checks(both)
    assert list(checks.result[:3]) == ["+0.200", "-0.100", "+0.000"] and list(checks.passed[:3]) == ["yes"] * 3
    worse = pd.concat([df.assign(quality=1.0), fake], ignore_index=True)
    assert report.adapter_checks(worse).passed.iloc[1] == "NO"
    assert "code_language" not in checks.index[3]           # dev0's changing preference is left out
    assert list(report.over_time(df).columns) == ["day 4", "day 7", "day 10"]
    assert report.teacher(examples).shape == (10, 5)


def test_a_collapsing_preference_fails(result):
    df = result[0].copy()
    df["follows_tone"] = df["follows_tone"].where(df["follows_tone"].isna(), df["day"] < 10)
    both = pd.concat([df, df.assign(condition="no_memory")], ignore_index=True)
    row = report.adapter_checks(both).iloc[3]
    assert row.passed == "NO" and "tone" in row.name


def test_teacher_answers_are_saved_with_their_ending(tmp_path):
    class Base(StubBaseModel):
        name, calls = "b", 0

        def sample_many(self, batch, *a):
            self.calls += len(batch)
            return [(m[-1]["content"] + "!", m[-1]["content"] != "cut") for m in batch]
    ask = [[{"role": "user", "content": x}] for x in ("a", "cut", "a")]
    base = Base()
    first = CachedBase(base, tmp_path).sample_many(ask, 10, 0.7, 0)
    assert first == [("a!", True), ("cut!", False), ("a!", True)] and base.calls == 2
    again = CachedBase(base, tmp_path)
    assert again.sample_many(ask, 10, 0.7, 0) == first and base.calls == 2
    again.sample_many(ask, 10, 0.7, 1)                      # another seed is another answer
    assert base.calls == 4


def test_anchors_stay_away_from_the_test_questions():
    for name in ("dev0", "test1", "test2", "test3"):
        items = load_items(user_config(name).data_dir / "eval_items.jsonl", EvalItem)
        assert not overlaps(items, [(a[:20], a) for a in ANCHORS])
    assert len(set(ANCHORS)) == 40
