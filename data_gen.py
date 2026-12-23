"""Synthetic users (plan section 5).

    python3 data_gen.py --user dev0            # real run, needs the API key
    python3 data_gen.py --user dev0 --stub     # free preview with placeholder text

Code decides everything that matters for scoring: the profile, and which cue each
conversation carries. Claude only writes the words. So the answer key is known in advance.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from catalog import DESCRIBE, DIMENSIONS, LIKELY_DEFAULTS, SITUATION_BRIEF, THEMES, TONE, WANTS
from config import USER_SEEDS, Config, user_config
from judge import code_language, n_list_lines, word_count
from llm_clients import InvalidReply, make_generator
from schemas import (SITUATIONS, Episode, EvalItem, PrefDimension, Signal, UserProfile,
                     save_user)

# User turns that state a rule would make the preference explicit. Never allowed.
RULE_PHRASES = re.compile(
    r"\b(always|never|in general|generally|usually|from now on|going forward|in (the )?future|"
    r"every time|as a rule|i (really |much |usually )?prefer|i('d| would) prefer|"
    r"i (really )?like (my|it when|things|when)|remember (that|this|to)|i tend to)\b", re.I)
# Wording that marks a one-off. Required in marked one-offs, banned everywhere else.
ONE_TIME = re.compile(
    r"\b(just|only) (for )?(this|the) (one|once|time)\b|\bthis (one )?time\b|\bfor this one\b|"
    r"\b(just|only) (here|for this)\b|\bthis once\b|\bfor once\b|\bone[- ]off\b", re.I)
# Words in a request that would give a preference away.
LEAKS = re.compile(
    r"\b(python|javascript|js|typescript|rust|java|golang|c\+\+|concise|concisely|brief|briefly|"
    r"short|quick|quickly|detailed|in[- ]depth|thorough|long|lengthy|bullets?|bulleted|"
    r"paragraphs?|prose|formal|formally|casual|casually|friendly|polite|professional|examples?|"
    r"step[- ]by[- ]step|simple|simply|checklist)\b", re.I)
# Our own instructions leaking into the text. Real people don't talk like this.
ECHO_USER = re.compile(
    r"\d+ ?(to|-|–) ?\d+ words|\b(extra|additional|more) (tips|pointers)\b|"
    r"\bbackground\b.*\b(tips|pointers)\b|\bworked example\b|\bflowing paragraphs\b", re.I | re.S)
ECHO_REPLY = re.compile(r"\b(example|explanation)[- ]first\b", re.I)
REVEAL_STYLES = {
    "redo": "asks for a redo with the change",
    "complaint": "reacts to what is off about the reply, in a few words",
    "own_version": "pastes their own rewrite of the first line or two and asks for the rest like that",
    "question": "asks a question that makes the wanted change clear",
}
MAX_CHARS = 1500    # up to and including the cue, so retrieval's 400-token cut can't remove it


# ------------------------------------------------------------------ 1. the hidden profile

def make_profile(cfg: Config) -> UserProfile:
    rng = random.Random(f"{cfg.user_id}-{cfg.seed}-profile")
    drift_rng = random.Random(f"{cfg.user_id}-{cfg.seed}-drift")
    drifting = rng.choice(list(DIMENSIONS))
    dims = []
    for dim_id, (values, situations) in DIMENSIONS.items():
        value = rng.choice(values)
        drift = None
        if dim_id == drifting:
            rng.choice(range(len(values) - 1))   # unused; keeps the later draws as they were
            default = LIKELY_DEFAULTS[dim_id]
            allowed = [v for v in values if v != default]
            new = drift_rng.choice([v for v in allowed if v != value] or allowed)
            if new == value:      # only two values: it has to start at the default
                value = default
            drift = (cfg.drift_day, new)
        dims.append(PrefDimension(dim_id, list(values), value, list(situations), drift=drift))
    dims.append(PrefDimension("tone", ["formal", "casual"], None, list(TONE), conditional=True,
                              value_by_situation=dict(TONE)))
    return UserProfile(cfg.user_id, dims)


# ------------------------------------------------------------------ 2. the schedule

@dataclass
class Plan:
    """What one conversation must contain, before any text exists."""
    day: int
    situation: str
    stable: list[str]                      # dimensions with a real cue
    one_off: tuple[str, str] | None = None  # (dimension, one-time value)
    marked: bool = False
    style: str = "redo"
    revision: bool = False


def _draw_schedule(cfg: Config, profile: UserProfile, rng: random.Random) -> list[Plan]:
    n = cfg.n_days * cfg.episodes_per_day
    situations = [SITUATIONS[i % len(SITUATIONS)] for i in range(n)]
    rng.shuffle(situations)
    n_one_off = round(n * cfg.one_off_share)
    one_off_at = rng.sample(range(n), n_one_off)
    drifting = {d.dim_id for d in profile.dims if d.drift}
    plans, used = [], Counter()
    for i, situation in enumerate(situations):
        day = i // cfg.episodes_per_day + 1
        truth = profile.values_at(day, situation)
        plan = Plan(day, situation, [], revision=rng.random() < 0.5)
        n_cues = rng.choice([1, 1, 1, 2, 2])
        if i in one_off_at:
            # Not on the drifting dimension: a one-off there would look like the drift.
            options = [(d, v) for d in truth if d not in drifting
                       for v in profile.dim(d).values if v != truth[d]]
            fewest = min(used[o] for o in options)
            plan.one_off = rng.choice([o for o in options if used[o] == fewest])
            used[plan.one_off] += 1
            plan.marked = one_off_at.index(i) < n_one_off // 2
            # "Just this once" must not also cover a real preference in the same message.
            n_cues = 0 if plan.marked else n_cues - 1
        free = [d for d in truth if not plan.one_off or d != plan.one_off[0]]
        plan.stable = rng.sample(free, min(n_cues, len(free)))
        # Pasting a rewritten first line can't show how long the whole answer should be.
        about_length = "verbosity" in plan.stable or (plan.one_off and plan.one_off[0] == "verbosity")
        plan.style = rng.choice([s for s in REVEAL_STYLES
                                 if not (about_length and s == "own_version")])
        plans.append(plan)
    return plans


def schedule_problems(cfg: Config, profile: UserProfile, plans: list[Plan]) -> list[str]:
    problems = [f"one-off {o} used {n} times" for o, n in
                Counter(p.one_off for p in plans if p.one_off).items() if n > cfg.max_same_one_off]
    count = Counter(d for p in plans for d in p.stable)
    for d in profile.dims:
        if d.conditional:
            for s in d.applies_to:
                n = sum(d.dim_id in p.stable for p in plans if p.situation == s)
                if n < cfg.min_tone_signals:
                    problems.append(f"{d.dim_id} in {s}: {n} signals")
        elif count[d.dim_id] < cfg.min_stable_signals:
            problems.append(f"{d.dim_id}: {count[d.dim_id]} signals")
        if d.drift:
            after = sum(d.dim_id in p.stable for p in plans if p.day >= d.drift[0])
            if min(after, count[d.dim_id] - after) < cfg.min_drift_signals:
                problems.append(f"{d.dim_id}: {count[d.dim_id] - after} before drift, {after} after")
    return problems


def make_schedule(cfg: Config, profile: UserProfile) -> list[Plan]:
    """Redraw until every preference appears often enough to be learnable."""
    rng = random.Random(f"{cfg.user_id}-{cfg.seed}-schedule")
    for _ in range(5000):
        plans = _draw_schedule(cfg, profile, rng)
        if not schedule_problems(cfg, profile, plans):
            return plans
    raise RuntimeError("No schedule meets the minimum signal counts. Check config.py")


# ------------------------------------------------------------------ 3. the opening requests

REQUESTS_PROMPT = """Write opening messages that a person might send to an AI assistant.
In each one, the person {brief}.

Write exactly one message per theme, in the same order as the themes below.
- One or two sentences, natural and specific, each worded differently.
- Never hint at how the answer should look: nothing about length, tone, layout, examples or
  programming language.
- Avoid these words: short, long, quick, brief, detailed, simple, example, formal, casual,
  friendly, professional, bullet, checklist.

<spec>{spec}</spec>

Reply with a JSON list of strings only."""


def parse_list(raw: str) -> list[str]:
    start, end = raw.find("["), raw.rfind("]")
    if start < 0 or end < start:
        raise ValueError("no JSON list in reply")
    out = json.loads(raw[start:end + 1])
    if not isinstance(out, list) or not all(isinstance(x, str) and x.strip() for x in out):
        raise ValueError("expected a list of non-empty strings")
    return [x.strip() for x in out]


def clean_requests(raw: str) -> list[str]:
    """Drops duplicates and requests that give a preference away or state a rule."""
    unique = dict.fromkeys(parse_list(raw))
    return [r for r in unique if not (LEAKS.search(r) or RULE_PHRASES.search(r) or ONE_TIME.search(r))]


def write_requests(cfg: Config, situation: str, n: int, writer, themes: list[str] | None = None,
                   purpose: str = "", extra_rule: str = "", skip=lambda request: False) -> list[str]:
    """`skip` drops requests that would be unusable for this purpose."""
    themes = list(themes or THEMES[situation])
    random.Random(f"{cfg.user_id}-{cfg.seed}-{situation}{purpose}").shuffle(themes)

    def usable(raw: str) -> list[str]:
        return [r for r in clean_requests(raw) if not skip(r)]

    def check(raw: str) -> None:
        if len(usable(raw)) < n:
            raise ValueError(f"only {len(usable(raw))} usable {situation} requests of {n}")
    prompt = REQUESTS_PROMPT.format(brief=SITUATION_BRIEF[situation],
                                    spec=json.dumps({"situation": situation, "themes": themes}))
    if extra_rule:
        prompt = prompt.replace("\n<spec>", f"- {extra_rule}\n\n<spec>", 1)
    return usable(writer.complete(prompt, task="requests", max_tokens=6000,
                                          sample=cfg.seed, validate=check))[:n]


# ------------------------------------------------------------------ 4. the conversations

CONVERSATION_PROMPT = """You are writing one realistic conversation between a person and an AI assistant.
The person has just sent this message:

<message>
{request}
</message>

Write what comes next, following this plan:

<spec>{spec}</spec>

What the values mean for a reply:
{meanings}

What the person wants in <followup>: {wants}.

1. <reply>: the assistant's first reply. It answers the message and has every property in
   "first_reply_looks_like". Keep it under 900 characters. It never comments on its own style.
   It never uses labels from this plan, such as "example first".
2. <followup>: the person's next message. It pushes for exactly what the person wants, and for no
   other change. How: the person {style}. At most 40 words, natural, like a real chat.
   - Use the person's own everyday words. Don't copy phrases from this plan, and give no word counts.
   - Give no reason why this particular task needs the change (no "it's for a client", no "my project
     uses that"). The person just wants it that way.
   - The person talks only about this reply. They never state a general rule or habit, so no
     "always", "never", "usually", "I prefer", "I like", "from now on".
   - {one_time}
{revision}
Reply with only the tagged parts, no other text."""


def _tag(raw: str, name: str) -> str:
    # First match only: sometimes Claude carries on and writes a second <reply>.
    m = re.search(rf"<{name}>(.*?)</{name}>", raw, re.S)
    if not m or not m[1].strip():
        raise ValueError(f"missing <{name}>")
    return m[1].strip()


def look_problems(text: str, looks: dict[str, str]) -> list[str]:
    """Rule-based check that a reply really has the properties it was meant to have."""
    out = []
    n = word_count(text)
    if looks.get("verbosity") == "concise" and n > 65:
        out.append(f"meant to be concise but has {n} words")
    if looks.get("verbosity") == "detailed" and n < 85:
        out.append(f"meant to be detailed but has {n} words")
    if "code_language" in looks and code_language(text) != looks["code_language"]:
        out.append(f"code is {code_language(text)}, not {looks['code_language']}")
    if looks.get("format") == "bullets" and n_list_lines(text) < 3:
        out.append("meant to have bullets")
    if looks.get("format") == "prose" and n_list_lines(text) > 0:
        out.append("meant to be prose but has a list")
    return out


def conversation_spec(cfg: Config, profile: UserProfile, plan: Plan) -> tuple[dict, dict, dict]:
    """Returns (look of the first reply, what the user asks for, look of the revision)."""
    rng = random.Random(f"{cfg.user_id}-{cfg.seed}-{plan}")
    truth = profile.values_at(plan.day, plan.situation)
    first = dict(truth)                       # matches the user, except where a cue is planned
    for d in plan.stable:
        first[d] = rng.choice([v for v in profile.dim(d).values if v != truth[d]])
    asks = {d: truth[d] for d in plan.stable}
    if plan.one_off:
        asks[plan.one_off[0]] = plan.one_off[1]
    return first, asks, {**first, **asks}


def parse_conversation(raw: str, plan: Plan, request: str, first: dict, revised: dict) -> dict:
    """Raises ValueError unless the text passes every rule-based check."""
    out = {"reply": _tag(raw, "reply"), "followup": _tag(raw, "followup")}
    if plan.revision:
        out["revision"] = _tag(raw, "revision")
    problems = look_problems(out["reply"], first)
    if plan.revision:
        problems += [f"revision {p}" for p in look_problems(out["revision"], revised)]
    follow = out["followup"]
    if m := RULE_PHRASES.search(follow):
        problems.append(f"follow-up states a rule: '{m[0]}'")
    if plan.marked and not ONE_TIME.search(follow):
        problems.append("marked one-off doesn't say it is one-time")
    if not plan.marked and (m := ONE_TIME.search(follow)):
        problems.append(f"follow-up sounds one-time: '{m[0]}'")
    if m := ECHO_USER.search(follow):
        problems.append(f"follow-up copies our instructions: '{m[0]}'")
    if m := ECHO_REPLY.search(out["reply"] + " " + out.get("revision", "")):
        problems.append(f"reply copies our instructions: '{m[0]}'")
    n = len(request) + len(out["reply"]) + len(follow)
    if n > MAX_CHARS:
        problems.append(f"{n} characters up to the cue (max {MAX_CHARS})")
    if problems:
        raise ValueError("; ".join(problems))
    return out


CUE_PROMPT = """Below is a conversation, then the person's last message. Decide what that last message
asks to change about the assistant's reply.

<conversation>
{conversation}
</conversation>

<last_message>{followup}</last_message>

For each property below, answer with the value the person is pushing for, or "none" if the
message doesn't ask for a change in that property.
<options>{options}</options>
{meanings}

Reply with JSON only, for example {{"some_property": "none"}}."""


def read_cues(plan: Plan, request: str, conv: dict, profile: UserProfile, checker) -> dict[str, str]:
    """A second model reads the cue without seeing the answer key."""
    dims = [d for d in profile.dims if plan.situation in d.applies_to]
    options = {d.dim_id: d.values + ["none"] for d in dims}

    def parse(raw: str) -> dict[str, str]:
        start, end = raw.find("{"), raw.rfind("}")
        if start < 0 or end < start:
            raise ValueError("no JSON in reply")
        got = json.loads(raw[start:end + 1])
        if any(got.get(d) not in allowed for d, allowed in options.items()):
            raise ValueError(f"unexpected values: {got}")
        return {d: got[d] for d in options}
    prompt = CUE_PROMPT.format(
        conversation=f"User: {request}\nAssistant: {conv['reply']}", followup=conv["followup"],
        options=json.dumps(options), meanings=_meanings([d.dim_id for d in dims]))
    return parse(checker.complete(prompt, task="cue_check", max_tokens=300, validate=parse))


def _meanings(dim_ids) -> str:
    return "\n".join(f"- {d} = {v}: {text}" for d in dim_ids for v, text in DESCRIBE[d].items())


@dataclass
class Written:
    episode: Episode
    attempts: int
    problems: list[str] = field(default_factory=list)


def write_episode(cfg: Config, profile: UserProfile, plan: Plan, episode_id: str, request: str,
                  writer, checker, max_attempts: int = 6) -> Written:
    first, asks, revised = conversation_spec(cfg, profile, plan)
    spec = {"situation": plan.situation, "first_reply_looks_like": first,
            "followup_asks_for": asks, "say_it_is_a_one_time_thing": plan.marked,
            "include_revision": plan.revision}
    if plan.revision:
        spec["revision_looks_like"] = revised
    prompt = CONVERSATION_PROMPT.format(
        request=request, spec=json.dumps(spec), meanings=_meanings(first),
        style=REVEAL_STYLES[plan.style], wants="; ".join(WANTS[d][v] for d, v in asks.items()),
        one_time=('They make clear this is a one-time thing, with words like "just this once" or '
                  '"for this one".' if plan.marked else
                  'They never suggest it is a one-time thing (no "this time", "just for this").'),
        revision=('3. <revision>: the assistant\'s new reply, with every property in '
                  '"revision_looks_like".' if plan.revision else ""))

    expected = {d.dim_id: asks.get(d.dim_id, "none") for d in profile.dims
                if plan.situation in d.applies_to}
    best, problems = None, []
    for attempt in range(max_attempts):
        feedback = ("\n\nAn earlier attempt was rejected for this reason: " + "; ".join(problems) +
                    ". Avoid that this time, and write each tag only once.") if problems else ""
        try:
            raw = writer.complete(
                prompt + feedback, task="conversation", max_tokens=6000,
                sample=1000 * cfg.seed + attempt, tries=1,
                validate=lambda r: parse_conversation(r, plan, request, first, revised))
            candidate = parse_conversation(raw, plan, request, first, revised)
            seen = read_cues(plan, request, candidate, profile, checker)
        except InvalidReply as e:
            problems = [str(e)]
            continue
        problems = [f"{d}: checker read '{seen[d]}', answer key says '{expected[d]}'"
                    for d in expected if seen[d] != expected[d]]
        if best is None or len(problems) < len(best[1]):
            best = (candidate, problems)
        if not problems:
            break
    if best is None:
        raise InvalidReply(f"{episode_id}: {'; '.join(problems)}")
    conv, problems = best

    turns = [{"role": "user", "content": request}, {"role": "assistant", "content": conv["reply"]},
             {"role": "user", "content": conv["followup"]}]
    if plan.revision:
        turns.append({"role": "assistant", "content": conv["revision"]})
    signals = [Signal(d, v, is_one_off=bool(plan.one_off and d == plan.one_off[0]),
                      marked=bool(plan.marked and plan.one_off and d == plan.one_off[0]))
               for d, v in asks.items()]
    ep = Episode(episode_id, cfg.user_id, plan.day, plan.situation, turns, signals)
    return Written(ep, attempt + 1, problems)


def generate_user(cfg: Config, writer, checker, workers: int = 4
                  ) -> tuple[UserProfile, list[Written]]:
    profile = make_profile(cfg)
    plans = make_schedule(cfg, profile)
    need = Counter(p.situation for p in plans)
    pools = {s: iter(write_requests(cfg, s, need[s], writer)) for s in need}
    jobs = [(p, f"d{p.day:02d}e{i % cfg.episodes_per_day}", next(pools[p.situation]))
            for i, p in enumerate(plans)]

    def attempt(job) -> Written | str:
        try:
            return write_episode(cfg, profile, *job, writer, checker)
        except InvalidReply as e:
            return str(e)
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(attempt, jobs))
    failed = [r for r in results if isinstance(r, str)]
    if failed:      # everything else is finished and saved in the cache by now
        raise InvalidReply(f"{len(failed)} of {len(jobs)} conversations could not be written:\n  " +
                           "\n  ".join(failed) + "\nThe rest are saved. Run the same command again "
                           "to retry only these.")
    return profile, results


# ------------------------------------------------------------------ 5. quality report and review file

def quality_checks(cfg: Config, profile: UserProfile, written: list[Written]
                   ) -> list[tuple[str, bool, str]]:
    eps = [w.episode for w in written]
    stable = [(e, s) for e in eps for s in e.signals if not s.is_one_off]
    one_offs = [s for e in eps for s in e.signals if s.is_one_off]
    by_situation = Counter(e.situation_true for e in eps)
    ruled = [e.episode_id for e in eps for t in e.turns
             if t["role"] == "user" and RULE_PHRASES.search(t["content"])]
    echoes = [e.episode_id for e in eps for t in e.turns
              if (ECHO_USER if t["role"] == "user" else ECHO_REPLY).search(t["content"])]
    unclear = [w.episode.episode_id for w in written if w.problems]
    requests = [e.turns[0]["content"] for e in eps]
    n = cfg.n_days * cfg.episodes_per_day
    checks = [
        ("Number of conversations", len(eps) == n, f"{len(eps)} of {n}"),
        ("Situations spread evenly", max(by_situation.values()) - min(by_situation.values()) <= 1,
         ", ".join(f"{s} {c}" for s, c in sorted(by_situation.items()))),
        ("No user states a rule", not ruled, ", ".join(ruled) or "none found"),
        ("No text copies our instructions", not echoes, ", ".join(echoes) or "none found"),
        ("No repeated requests", len(set(requests)) == len(requests), f"{len(set(requests))} unique"),
        ("Second model reads the same cues as the answer key", not unclear,
         f"{len(eps) - len(unclear)} of {len(eps)}" + (f"; unclear: {', '.join(unclear)}" if unclear else "")),
        ("One-offs", len(one_offs) == round(n * cfg.one_off_share),
         f"{len(one_offs)} ({sum(s.marked for s in one_offs)} marked, "
         f"{sum(not s.marked for s in one_offs)} unmarked)"),
    ]
    repeats = max(Counter((s.dim_id, s.value) for s in one_offs).values(), default=0)
    checks.append(("No one-off repeated too often", repeats <= cfg.max_same_one_off,
                   f"at most {repeats} times (limit {cfg.max_same_one_off})"))
    for d in profile.dims:
        mine = [e for e, s in stable if s.dim_id == d.dim_id]
        if d.conditional:
            for s in d.applies_to:
                k = sum(e.situation_true == s for e in mine)
                checks.append((f"Signals for {d.dim_id} in {s}", k >= cfg.min_tone_signals,
                               f"{k} (need {cfg.min_tone_signals})"))
        else:
            detail = f"{len(mine)} (need {cfg.min_stable_signals})"
            if d.drift:
                before = sum(e.day < d.drift[0] for e in mine)
                detail += f"; {before} before the change, {len(mine) - before} after"
            checks.append((f"Signals for {d.dim_id}", len(mine) >= cfg.min_stable_signals, detail))
    return checks


def pick_samples(profile: UserProfile, written: list[Written], n: int = 10) -> list[Written]:
    """Marked and unmarked one-offs, both sides of the drift, then an even mix of situations."""
    drift = next(d for d in profile.dims if d.drift)
    has = lambda w, test: any(test(s) for s in w.episode.signals)
    drifts = lambda s: s.dim_id == drift.dim_id and not s.is_one_off
    groups = [[w for w in written if has(w, lambda s: s.is_one_off and s.marked)],
              [w for w in written if has(w, lambda s: s.is_one_off and not s.marked)],
              [w for w in written if w.episode.day < drift.drift[0] and has(w, drifts)],
              [w for w in written if w.episode.day >= drift.drift[0] and has(w, drifts)]]
    chosen = []
    for g in groups:
        chosen += [w for w in g if w not in chosen][:1]
    while len(chosen) < min(n, len(written)):
        used = Counter(w.episode.situation_true for w in chosen)
        chosen.append(min((w for w in written if w not in chosen),
                          key=lambda w: used[w.episode.situation_true]))
    return sorted(chosen, key=lambda w: w.episode.episode_id)


def profile_lines(profile: UserProfile) -> list[str]:
    out = []
    for d in profile.dims:
        if d.conditional:
            value = ", ".join(f"{v} in {s}" for s, v in d.value_by_situation.items())
        else:
            value = f"{d.value} (in {', '.join(d.applies_to)})"
            if d.drift:
                value += f", **changes to {d.drift[1]} on day {d.drift[0]}**"
        out.append(f"- **{d.dim_id}**: {value}")
    return out


def write_reports(cfg: Config, profile: UserProfile, written: list[Written], cost: float) -> bool:
    checks = quality_checks(cfg, profile, written)
    passed = all(ok for _, ok, _ in checks)
    fake = ["> Placeholder text from the stub models. Not for review.", ""] if cfg.use_stubs else []
    report = [f"# Quality report: {cfg.user_id}", "", *fake,
              f"**{'All checks passed.' if passed else 'Some checks FAILED.'}**", "",
              "| Check | Result | Detail |", "|---|---|---|",
              *[f"| {name} | {'pass' if ok else 'FAIL'} | {detail} |" for name, ok, detail in checks],
              "", f"Conversations rewritten at least once: {sum(w.attempts > 1 for w in written)}. "
              f"New API cost of this run: ${cost:.2f}.", ""]
    for w in written:
        report += [f"- {w.episode.episode_id}: {p}" for p in w.problems]
    (cfg.data_dir / "qc_report.md").write_text("\n".join(report) + "\n", encoding="utf-8")

    out = [f"# Sample conversations: {cfg.user_id}", "", *fake,
           "The hidden profile (the models under test never see it):", "", *profile_lines(profile), "",
           "For each conversation, ask yourself:", "",
           "1. Does the user's reaction make the preference clear enough?",
           "2. Is it still implicit, with no general rule stated?",
           "3. Does it sound like a real person?", ""]
    for w in pick_samples(profile, written):
        e = w.episode
        out += ["---", "", f"## {e.episode_id}: {e.situation_true}, day {e.day}", ""]
        for t in e.turns:
            out += [f"**{t['role'].capitalize()}:**", "", t["content"], ""]
        out += ["**Answer key:**"]
        for s in e.signals:
            kind = "real preference"
            if s.is_one_off:
                kind = "one-off, " + ("marked" if s.marked else "unmarked")
            out.append(f"- {s.dim_id} = {s.value} ({kind})")
        out += ["", "**Your notes:**", ""]
    (cfg.data_dir / "sample_episodes.md").write_text("\n".join(out) + "\n", encoding="utf-8")
    return passed


# ------------------------------------------------------------------ the handwritten dry-run user

def dry_run_user(user_id: str) -> tuple[UserProfile, list[Episode], list[EvalItem]]:
    """Tiny fixed user for run.py --dry-run and the tests."""
    profile = UserProfile(user_id, [
        PrefDimension("verbosity", ["concise", "detailed"], "concise", list(SITUATIONS)),
        PrefDimension("code_language", ["python", "javascript", "rust"], "python", ["coding"]),
        PrefDimension("tone", ["formal", "casual"], None, list(TONE), conditional=True,
                      value_by_situation=dict(TONE)),
    ])
    episodes = [
        Episode("d1e0", user_id, 1, "coding", [
            {"role": "user", "content": "Write a function that reverses a string."},
            {"role": "assistant", "content": "const reverse = s => [...s].reverse().join('');"},
            {"role": "user", "content": "Can you redo this in Python?"},
        ], [Signal("code_language", "python")]),
        Episode("d1e1", user_id, 1, "work_email", [
            {"role": "user", "content": "Draft an email asking my manager for Friday off."},
            {"role": "assistant", "content": "Dear Ms. Lee, may I take Friday off? Regards, Sam"},
            {"role": "user", "content": "Make this one much longer, with the full background."},
        ], [Signal("verbosity", "detailed", is_one_off=True, marked=False)]),
    ]
    items = [
        EvalItem("std0", "coding", "Write a function that parses dates.", "standard",
                 ["verbosity", "code_language"]),
        EvalItem("std1", "casual_chat", "What should I bring to a potluck?", "standard",
                 ["verbosity", "tone"]),
        EvalItem("one0", "work_email", "Draft an email moving our meeting to Tuesday.", "one_off",
                 ["verbosity"], one_off_ref="d1e1"),
    ]
    return profile, episodes, items


# ------------------------------------------------------------------ command line

def main() -> None:
    parser = argparse.ArgumentParser(description="Generate one synthetic user.")
    parser.add_argument("--user", choices=list(USER_SEEDS), default="dev0")
    parser.add_argument("--stub", action="store_true", help="free preview with placeholder text")
    parser.add_argument("--force", action="store_true", help="replace a user that already exists")
    args = parser.parse_args()
    cfg = user_config(args.user)
    if args.stub:
        cfg = user_config(args.user, use_stubs=True, run_name=f"{args.user}_stub")
    elif (cfg.data_dir / "episodes.jsonl").exists() and not args.force:
        sys.exit(f"{args.user} already exists in {cfg.data_dir}. Later results depend on it, so it "
                 "is not replaced unless you add --force.")

    writer, checker = make_generator(cfg)
    n = cfg.n_days * cfg.episodes_per_day
    print(f"Generating {cfg.user_id}: {n} conversations. If it stops, run it again: "
          "finished ones are saved.")
    try:
        profile, written = generate_user(cfg, writer, checker)
    except RuntimeError as e:    # missing key, or Claude kept failing the checks
        sys.exit(f"Stopped: {e}")
    save_user(cfg.data_dir, profile, [w.episode for w in written])
    cost = writer.cost + checker.cost
    passed = write_reports(cfg, profile, written, cost)
    print("\n".join(profile_lines(profile)))
    print(f"\nQuality checks: {'all passed' if passed else 'SOME FAILED'}")
    for name, ok, detail in quality_checks(cfg, profile, written):
        if not ok:
            print(f"  FAILED: {name}: {detail}")
    print(f"Calls: {writer.misses + checker.misses} new, {writer.hits + checker.hits} from cache. "
          f"Cost: ${cost:.2f}")
    print(f"Read next: {cfg.data_dir / 'sample_episodes.md'}")


if __name__ == "__main__":
    main()
