"""Tells habits from one-time requests (plan sections 9.1 and 9.2).

    python3 patterns.py --user dev0                  # needs the API key, no GPU
    python3 patterns.py --user test1 test2 test3     # several users, one after the other

Night by night, Claude lists what the user asked to have changed and keeps a list of patterns. A fixed
grader then scores every pattern: 1 = a lasting habit, 0 = a one-time request. The result is saved in
data/<user>/patterns.json, and the adapter training turns the scores into weights (consolidation.py).

Neither prompt says which kinds of preferences exist, just like the text profile's. Night 3 only uses
what happened up to day 3. The answer key is used at the very end, only to check how well this worked.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from pathlib import Path

from catalog import WANTS
from config import USER_SEEDS, Config, user_config
from llm_clients import make_generator
from schemas import SITUATIONS, Episode, Pattern, UserProfile, load_user

FIND = """You keep track of what one user asks an AI assistant to change, so that habits can later be told
apart from one-time requests.

<known_patterns>
{known}
</known_patterns>

<conversations>
{conversations}
</conversations>

For each conversation, say which kind of task it is ({situations}), and list every wish the user shows
about how the assistant should answer. The user rarely states a preference. Look at what they ask to have
changed.
- List different wishes separately, even when they are in the same message.
- Leave out wishes about the topic itself, such as adding a fact. A wish only counts if it could also come
  up with a completely different request.
- Give each wish a pattern: a known one if it is the same wish, otherwise a new one (N1, N2, ...). Use the
  same new name when several of these conversations show the same wish.
- The same wish can hold for one kind of task and not for another. If the user has wanted the opposite in
  this kind of task before, start a new pattern, even if you know the wish from other kinds of tasks.
- In "opposite_of", list the patterns, known or new, that want the opposite in the same kind of task.

Reply with JSON only, with every conversation, also those without wishes. "quote" is the user's exact words,
including any words that limit the wish. "description" is only needed for a new pattern: a few words that
start with "wants".
{{"conversations": [{{"id": "...", "situation": "...", "wishes": [{{"quote": "...", "pattern": "P1 or N1",
"description": "wants ...", "opposite_of": []}}]}}]}}"""

# Fixed: may be changed while looking at dev0, never because of a test user (R5).
GRADE = """Is something that a user asked an AI assistant for a lasting habit, or a one-time request?

Today is day {day}.

<pattern>
{pattern}
</pattern>

<opposite_requests>
{opposites}
</opposite_requests>

How likely is it that the user still wants this in their next conversation of the same kind, without having
to ask for it?
- Asking once is weak evidence. Asking for the same thing on several days is strong evidence.
- Words that limit a request to the moment, such as "just this once" or "for this one", mean that it is a
  one-time request.
- If the user usually asks for the opposite, a single exception is probably a one-time request.
- People also change their minds. If the opposite only started later, and nobody asked for this since, then
  this is probably out of date.

Reply with JSON only: {{"reason": "one short sentence", "score": <a number from 0 to 1>}}"""


def _json(reply: str) -> dict:
    start, end = reply.find("{"), reply.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON in the reply")
    out = json.loads(reply[start:end + 1])      # JSONDecodeError is a ValueError
    if not isinstance(out, dict):
        raise ValueError("the reply is not a JSON object")
    return out


# ------------------------------------------------------------------ finding patterns

def _seen_in(p: Pattern) -> str:
    return ", ".join(f"{s} {n}x" for s, n in Counter(e["situation"] for e in p.evidence).most_common())


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


def read_wishes(reply: str, patterns: list[Pattern], today: list[Episode]) -> list[dict]:
    """The conversations in Claude's reply. Raises ValueError if anything doesn't fit."""
    found = _json(reply).get("conversations")
    if not isinstance(found, list) or sorted(c.get("id", "") for c in found) != sorted(e.episode_id for e in today):
        raise ValueError("the reply must list every conversation once")
    said = {e.episode_id: _words(" ".join(t["content"] for t in e.turns if t["role"] == "user")) for e in today}
    known, new = {p.pattern_id for p in patterns}, set()
    for c in found:
        if c.get("situation") not in SITUATIONS:
            raise ValueError(f"unknown kind of task: {c.get('situation')!r}")
        for w in c.get("wishes", []):
            name, quote = w.get("pattern"), _words(str(w.get("quote", "")))
            if name not in known | new:
                if not re.fullmatch(r"N\d+", str(name)) or not str(w.get("description", "")).strip():
                    raise ValueError(f"pattern {name!r} is not known, and not a new one with a description")
                new.add(name)
            if not quote or len(quote & said[c["id"]]) < 0.8 * len(quote):
                raise ValueError(f"these are not the user's words: {w.get('quote')!r}")
    for w in (w for c in found for w in c.get("wishes", [])):
        if not set(w.get("opposite_of") or []) <= known | new:
            raise ValueError(f"unknown pattern in opposite_of: {w['opposite_of']}")
    return found


def add_day(patterns: list[Pattern], today: list[Episode], writer) -> set[str]:
    """Adds today's wishes to the patterns. Returns the ids of the patterns that were touched."""
    known = "\n".join(f"{p.pattern_id}: {p.description} (seen in {_seen_in(p)})" for p in patterns) or "(none yet)"
    prompt = FIND.format(known=known, situations=", ".join(SITUATIONS), conversations="\n\n".join(
        f'<conversation id="{e.episode_id}">\n{e.text()}\n</conversation>' for e in today))
    reply = writer.complete(prompt, task="patterns", max_tokens=6000,
                            validate=lambda r: read_wishes(r, patterns, today))
    by_id, touched = {p.pattern_id: p for p in patterns}, set()
    day_of, new = {e.episode_id: e.day for e in today}, {}

    def create(description: str) -> Pattern:
        p = Pattern(f"P{len(patterns) + 1}", description)
        patterns.append(p)
        by_id[p.pattern_id] = p
        return p
    found = sorted(read_wishes(reply, patterns, today), key=lambda c: c["id"])
    wishes = [(c, w) for c in found for w in c.get("wishes", [])]
    for _, w in wishes:
        if w["pattern"] not in by_id and w["pattern"] not in new:
            new[w["pattern"]] = create(next(x["description"].strip() for _, x in wishes
                                            if x["pattern"] == w["pattern"] and x.get("description")))
    split: dict[tuple[str, str], Pattern] = {}
    for c, w in wishes:
        find = lambda name: new.get(name) or by_id[name]      # noqa: E731
        p, here = find(w["pattern"]), c["situation"]
        opposites = {find(o).pattern_id for o in w.get("opposite_of") or []} - {p.pattern_id}
        # Claude may miss that a wish is new for this kind of task. If the user wanted the opposite here
        # before, and never this, it becomes a pattern of its own.
        if (any(e["situation"] == here for o in opposites for e in by_id[o].evidence)
                and p.evidence and all(e["situation"] != here for e in p.evidence)):
            p = split.get((p.pattern_id, here)) or split.setdefault(
                (p.pattern_id, here), create(f"{p.description} ({here})"))
        if c["id"] not in p.episode_ids:
            p.evidence.append({"episode_id": c["id"], "day": day_of[c["id"]], "situation": here, "quote": w["quote"]})
        p.opposites = sorted(set(p.opposites) | opposites)
        touched.add(p.pattern_id)
    return touched


# ------------------------------------------------------------------ grading them

def _show(p: Pattern, quotes: int = 5) -> str:
    times = "once" if p.count == 1 else f"in {p.count} conversations"
    days = f"day {p.first_day}" if p.first_day == p.last_day else f"days {p.first_day} to {p.last_day}"
    return "\n".join([f"The user {p.description}", f"Seen {times}, {days} ({_seen_in(p)}):"]
                     + [f'- day {e["day"]}, {e["situation"]}: "{e["quote"]}"' for e in p.evidence[-quotes:]])


def opposites_of(p: Pattern, patterns: list[Pattern]) -> list[Pattern]:
    """In both directions: if A is the opposite of B, then B is the opposite of A."""
    return [o for o in patterns if o is not p and (o.pattern_id in p.opposites or p.pattern_id in o.opposites)]


def read_score(reply: str) -> float:
    score = _json(reply).get("score")
    if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 1:
        raise ValueError(f"score out of range: {score!r}")
    return float(score)


def grade(p: Pattern, patterns: list[Pattern], day: int, writer) -> float:
    prompt = GRADE.format(day=day, pattern=_show(p),
                          opposites="\n\n".join(_show(o) for o in opposites_of(p, patterns)) or "(none)")
    return read_score(writer.complete(prompt, task="grade", max_tokens=2000, validate=read_score))


def find_patterns(episodes: list[Episode], writer, workers: int = 4) -> dict[int, list[Pattern]]:
    """Lives through every day. Returns the list of patterns as it was after each night."""
    patterns: list[Pattern] = []
    nights = {}
    for day in sorted({e.day for e in episodes}):
        touched = add_day(patterns, [e for e in episodes if e.day == day], writer)
        # A pattern is graded again when it is seen, and when its opposite is: that may have replaced it.
        todo = [p for p in patterns if p.pattern_id in touched
                or touched & {o.pattern_id for o in opposites_of(p, patterns)}]
        with ThreadPoolExecutor(workers) as pool:
            for p, score in zip(todo, pool.map(lambda p: grade(p, patterns, day, writer), todo)):
                p.score = score
        nights[day] = copy.deepcopy(patterns)
        print(f"Night {day}: {len(touched)} patterns seen, {len(patterns)} known", flush=True)
    return nights


# ------------------------------------------------------------------ saving and loading

def version(cfg: Config, episodes: list[Episode]) -> str:
    """Changes when the conversations, the prompts or the model change."""
    parts = [FIND, GRADE, cfg.generator_model, cfg.use_stubs, [[e.day, e.text()] for e in episodes]]
    return hashlib.sha256(json.dumps(parts).encode("utf-8")).hexdigest()[:16]


def save_patterns(cfg: Config, episodes: list[Episode], nights: dict[int, list[Pattern]]) -> None:
    data = {"version": version(cfg, episodes), "nights": {d: [asdict(p) for p in ps] for d, ps in nights.items()}}
    (cfg.data_dir / "patterns.json").write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")


def load_patterns(cfg: Config, episodes: list[Episode]) -> dict[int, list[Pattern]]:
    path, how = cfg.data_dir / "patterns.json", f"Run first: python3 patterns.py --user {cfg.user_id}"
    if not path.exists():
        raise FileNotFoundError(f"{path} doesn't exist. {how}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data["version"] != version(cfg, episodes):
        raise ValueError(f"{path} belongs to other conversations or prompts. {how}")
    return {int(d): [Pattern(**p) for p in ps] for d, ps in data["nights"].items()}


# ------------------------------------------------------------------ checking against the answer key

MATCH = """A user asked an AI assistant for something. Which of these wishes is it?

<asked>
{asked}
</asked>

<options>{options}</options>

Reply with JSON only: {{"match": "<one of the options, or none>"}}"""


def label(patterns: list[Pattern], profile: UserProfile, episodes: list[Episode], checker) -> dict[str, str]:
    """What each pattern really was: stable, one_off, outdated (changed on day 6), mixed or unmatched.
    Uses the answer key. Only for our analysis: training never sees this."""
    options = {f"{d}={v}": text for d, values in WANTS.items() for v, text in values.items()}
    by_id, last = {e.episode_id: e for e in episodes}, max(e.day for e in episodes)

    def read(reply: str) -> str:
        match = _json(reply).get("match")
        if match not in options and match != "none":
            raise ValueError(f"not an option: {match!r}")
        return match

    def one(p: Pattern) -> str:
        asked = "\n".join([p.description] + [e["quote"] for e in p.evidence[-3:]])
        match = read(checker.complete(MATCH.format(asked=asked, options=json.dumps(options)), task="match",
                                      max_tokens=100, validate=read))
        dim, _, value = match.partition("=")
        signals = [(s, by_id[i].situation_true) for i in p.episode_ids for s in by_id[i].signals
                   if (s.dim_id, s.value) == (dim, value)]
        one_offs = sum(s.is_one_off for s, _ in signals)
        if not signals:
            return "unmatched"
        if 2 * one_offs == len(signals):
            return "mixed"
        if 2 * one_offs > len(signals):
            return "one_off"
        current = sum(profile.values_at(last, where).get(dim) == value for s, where in signals if not s.is_one_off)
        return "stable" if 2 * current > len(signals) - one_offs else "outdated"
    with ThreadPoolExecutor(8) as pool:
        return dict(zip([p.pattern_id for p in patterns], pool.map(one, patterns)))


def main() -> None:
    parser = argparse.ArgumentParser(description="Find and grade one user's patterns, night by night.")
    parser.add_argument("--user", nargs="+", choices=list(USER_SEEDS), default=["dev0"])
    parser.add_argument("--stub", action="store_true", help="fake answers: free, meaningless")
    args = parser.parse_args()
    for user in args.user:
        print(f"\n=== {user} ===", flush=True)
        run(user_config(user, **(dict(use_stubs=True, run_name=f"{user}_stub") if args.stub else {})))


def run(cfg: Config) -> None:
    profile, episodes = load_user(cfg.data_dir)
    writer, checker = make_generator(cfg)
    try:
        nights = find_patterns(episodes, writer)
        save_patterns(cfg, episodes, nights)
        labels = label(nights[max(nights)], profile, episodes, checker)
    except RuntimeError as e:
        sys.exit(f"Stopped: {e}")
    (cfg.data_dir / "patterns_labels.json").write_text(json.dumps(labels, indent=1), encoding="utf-8")
    import report
    text = report.pattern_review(cfg)
    Path(cfg.data_dir / "patterns_review.md").write_text(text, encoding="utf-8")
    print("\n" + text)
    print(f"Cost: ${writer.cost + checker.cost:.2f}. Saved in {cfg.data_dir / 'patterns.json'}")


if __name__ == "__main__":
    main()
