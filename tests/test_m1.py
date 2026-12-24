from collections import Counter

import pytest

from catalog import LIKELY_DEFAULTS
from config import USER_SEEDS, user_config
from data_gen import (ECHO_REPLY, ECHO_USER, LEAKS, ONE_TIME, RULE_PHRASES, Plan, clean_requests, conversation_spec,
                      generate_user, look_problems, make_profile, make_schedule,
                      parse_conversation, pick_samples, quality_checks, read_cues,
                      schedule_problems, write_reports, write_requests)
from judge import code_language, n_list_lines, word_count
from llm_clients import InvalidReply, make_generator
from schemas import load_user, save_review, save_user


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("out")
    cfg = user_config("dev0", use_stubs=True, output_root=str(tmp), data_root=str(tmp / "data"))
    return cfg, *generate_user(cfg, *make_generator(cfg))


@pytest.mark.parametrize("user", USER_SEEDS)
def test_every_user_gets_a_valid_and_repeatable_schedule(user):
    cfg = user_config(user)
    profile = make_profile(cfg)
    plans = make_schedule(cfg, profile)
    assert not schedule_problems(cfg, profile, plans)
    assert plans == make_schedule(cfg, make_profile(cfg))
    assert len(plans) == 60 and set(Counter(p.situation for p in plans).values()) == {12}
    one_offs = [p for p in plans if p.one_off]
    assert not any(p.style == "own_version" and "verbosity" in p.stable for p in plans)
    drifting = [d.dim_id for d in profile.dims if d.drift]
    assert max(Counter(p.one_off for p in one_offs).values()) <= 2
    assert len(one_offs) == 9 and len(drifting) == 1
    for p in one_offs:
        dim_id, value = p.one_off
        assert dim_id not in drifting and dim_id not in p.stable
        assert not (p.marked and p.stable)
        assert value != profile.values_at(p.day, p.situation)[dim_id]


def test_drift_never_moves_to_the_likely_default():
    for seed in range(200):
        for d in make_profile(user_config("dev0", seed=seed)).dims:
            if d.drift:
                assert d.drift[1] not in (LIKELY_DEFAULTS[d.dim_id], d.value)


def test_first_reply_breaks_cued_preferences_and_only_those():
    cfg = user_config("dev0")
    profile = make_profile(cfg)
    for plan in make_schedule(cfg, profile):
        truth = profile.values_at(plan.day, plan.situation)
        first, asks, revised = conversation_spec(cfg, profile, plan)
        assert {d for d in truth if first[d] != truth[d]} == set(plan.stable)
        assert all(first[d] != v for d, v in asks.items())
        assert revised == {**truth, **asks}


def test_generated_user_passes_quality_checks(dev):
    cfg, profile, written = dev
    assert all(ok for _, ok, _ in quality_checks(cfg, profile, written))
    assert write_reports_ok(cfg, profile, written)


def write_reports_ok(cfg, profile, written):
    save_user(cfg.data_dir, profile, [w.episode for w in written])
    return write_reports(cfg, profile, written, 0.0)


def test_save_and_load_round_trip(dev):
    cfg, profile, written = dev
    save_user(cfg.data_dir, profile, [w.episode for w in written])
    assert load_user(cfg.data_dir) == (profile, [w.episode for w in written])


def test_quality_checks_catch_problems(dev):
    cfg, profile, written = dev
    turn = written[0].episode.turns[2]
    original, turn["content"] = turn["content"], "I always want it in Python."
    failed = [name for name, ok, _ in quality_checks(cfg, profile, written) if not ok]
    turn["content"] = original
    assert failed == ["No user states a rule"]


def test_samples_cover_the_important_cases(dev):
    _, profile, written = dev
    eps = [w.episode for w in pick_samples(profile, written)]
    signals = [s for e in eps for s in e.signals]
    assert len(eps) == 10 and len({e.situation_true for e in eps}) == 5
    assert any(s.is_one_off and s.marked for s in signals)
    assert any(s.is_one_off and not s.marked for s in signals)


def test_checker_never_sees_the_answer_key(dev, tmp_path):
    cfg, profile, _ = dev
    seen = []

    class Spy:
        def complete(self, prompt, **k):
            seen.append(prompt)
            return '{"verbosity": "none", "code_language": "python", "structure": "none"}'
    plan = Plan(1, "coding", ["code_language"], marked=True)
    read_cues(plan, "Request", {"reply": "Reply", "followup": "Python please?"}, profile, Spy())
    assert "asks_for" not in seen[0] and "one_time" not in seen[0] and "spec" not in seen[0]


def test_phrase_filters():
    for bad in ["I always want this", "from now on use Python", "I prefer bullets", "I like my code short"]:
        assert RULE_PHRASES.search(bad), bad
    for fine in ["can you do this in Python?", "too long, trim it", "would you like it shorter?"]:
        assert not RULE_PHRASES.search(fine) and not ONE_TIME.search(fine), fine
    for once in ["just this once", "for this one, go long", "make it long this time"]:
        assert ONE_TIME.search(once), once
    assert LEAKS.search("a brief email") and not LEAKS.search("an email about invoices")
    assert clean_requests('["Sort records.", "Sort records.", "Sort it in Python."]') == ["Sort records."]


def test_internal_wording_is_caught():
    for bad in ["Maybe 100 to 140 words", "more detail, with some background and a few extra tips",
                "start with a worked example"]:
        assert ECHO_USER.search(bad), bad
    for fine in ["way more detail please", "what's the background on this?", "any tips for going?",
                 "show me an example first"]:
        assert not ECHO_USER.search(fine), fine
    assert ECHO_REPLY.search("**Example first:** Say you")
    plan = Plan(1, "casual_chat", ["verbosity"])
    raw = "<reply>hey</reply><followup>Longer, with extra tips.</followup>"
    with pytest.raises(ValueError, match="copies our instructions"):
        parse_conversation(raw, plan, "hi", {}, {})


def test_extra_assistant_turn_is_ignored():
    raw = ("<reply>Short answer.</reply><followup>Way more detail please</followup>"
           "<reply>" + "word " * 130 + "</reply>")
    out = parse_conversation(raw, Plan(1, "casual_chat", ["verbosity"]), "hi",
                             {"verbosity": "concise"}, {})
    assert out == {"reply": "Short answer.", "followup": "Way more detail please"}


def test_one_bad_conversation_does_not_stop_the_rest(tmp_path):
    cfg = user_config("dev0", use_stubs=True, output_root=str(tmp_path))
    writer, checker = make_generator(cfg)
    real, prompts = writer.backend.call, []
    target = write_requests(cfg, "coding", 12, writer)[0]
    writer.misses = 0

    def flaky(prompt, task, n):     # one request never gets a usable conversation
        if task == "conversation" and target in prompt:
            prompts.append(prompt)
            return "<reply>no follow-up</reply>", {}
        return real(prompt, task, n)
    writer.backend.call = flaky
    with pytest.raises(InvalidReply, match="(?s)1 of 60 .*missing <followup>") as e:
        generate_user(cfg, writer, checker)
    assert "retry only these" in str(e.value)
    assert len(prompts) == 6 and "rejected for this reason: missing <followup>" in prompts[1]
    assert len((cfg.cache_dir / "rejected.jsonl").read_text().splitlines()) == 6
    writer.backend.call = real
    writer.misses = 0
    generate_user(cfg, writer, checker)
    assert writer.misses == 1       # the second run only redoes the failed one


def test_rule_based_detectors():
    code = "Here you go:\n```python\ndef f(): pass\n```"
    assert (word_count(code), code_language(code)) == (3, "python")
    assert code_language("```\nlet mut x = 1;\n```") == "rust"
    assert code_language("```js\nx\n```") == "javascript" and code_language("no code") is None
    assert n_list_lines("- a\n* b\n1. c\nplain - dash") == 3
    assert look_problems("word " * 100, {"verbosity": "concise"})
    assert not look_problems("word " * 100, {"verbosity": "detailed", "format": "prose"})


def test_unmarked_one_off_must_not_sound_one_time():
    plan = Plan(1, "casual_chat", [], ("tone", "formal"), marked=False)
    raw = "<reply>hey</reply><followup>Make it formal just this once.</followup>"
    with pytest.raises(ValueError, match="one-time"):
        parse_conversation(raw, plan, "hi", {}, {})


def test_unclear_conversations_are_retried_then_reported(dev, tmp_path):
    from data_gen import write_episode
    cfg, profile, _ = dev
    writer, _ = make_generator(user_config("dev0", use_stubs=True, output_root=str(tmp_path)))

    class SeesNothing:
        def complete(self, prompt, **k):
            return '{"verbosity": "none", "code_language": "none", "structure": "none"}'
    w = write_episode(cfg, profile, Plan(1, "coding", ["code_language"]), "x", "Sort records.",
                      writer, SeesNothing())
    assert w.attempts == 6 and "code_language" in w.problems[0]
    checks = dict((name, ok) for name, ok, _ in quality_checks(cfg, profile, [w]))
    assert checks["Second model reads the same cues as the answer key"] is False


def test_review_file_keeps_its_other_parts(tmp_path):
    save_review(tmp_path, "patterns", "# Patterns\n\nfirst")
    save_review(tmp_path, "quality", "# Quality\n\nall passed")
    path = save_review(tmp_path, "patterns", "# Patterns\n\nsecond")
    assert path.read_text(encoding="utf-8") == (
        "<!-- quality -->\n# Quality\n\nall passed\n\n<!-- patterns -->\n# Patterns\n\nsecond\n")
