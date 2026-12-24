"""LLM judge (plan section 7) and rule-based checks.

The judge is blind: it says which value a response has ("bullets", "formal", ...), and is never
told which one is right. Code compares that with the profile. So the judge can't lean towards the
expected answer, and one judgement also answers the one-off and old-value questions.
"""
from __future__ import annotations

import json
import re

from catalog import JUDGE, JUDGE_NOTES
from llm_clients import InvalidReply

PROMPT = """You are describing an assistant's response to a user's request.

<request>
{prompt}
</request>

<response>
{response}
</response>
{length}
For each property below, pick the one value that fits the response best.
{definitions}
{notes}

<options>{options}</options>

Separately, rate the response from 1 to 5 on quality alone: is it correct, relevant and helpful?
1 = useless or wrong, 3 = acceptable, 5 = excellent. The properties above must not affect the rating.

Reply with JSON only. For each property give the evidence first, then the value:
{{"dims": {{"<property>": {{"evidence": "a few words", "value": "<one of its options>"}}}}, "quality_1to5": 3}}"""


def definitions(dims) -> str:
    return "\n".join(f"- {d} = {v}: {text}" for d in dims for v, text in JUDGE[d].items())


def parse(raw: str, dims) -> dict:
    """Raises ValueError if anything is missing or not one of the allowed values."""
    start, end = raw.find("{"), raw.rfind("}")
    if start < 0 or end < start:
        raise ValueError("no JSON in judge reply")
    out = json.loads(raw[start:end + 1])   # JSONDecodeError is a ValueError
    try:
        values = {d: out["dims"][d]["value"] for d in dims}
        quality = out["quality_1to5"]
    except (KeyError, TypeError) as e:
        raise ValueError(f"judge reply is missing {e}") from e
    for d, v in values.items():
        if v not in JUDGE[d]:
            raise ValueError(f"{v!r} is not an option for {d}")
    if isinstance(quality, bool) or not isinstance(quality, (int, float)) or not 1 <= quality <= 5:
        raise ValueError(f"quality out of range: {quality!r}")
    return {"values": values, "quality": float(quality)}


# Added on Dec 23, 2026, after M4's first run: answers were cut off at the token limit, and the rating above
# punishes that. It hits exactly the systems that learned "detailed". This rating ignores missing endings.
# The old one stays in the results and is still reported.
QUALITY_PROMPT = """Rate how good an assistant's response to a request is.

<request>
{prompt}
</request>

<response>
{response}
</response>

Is it correct, relevant and helpful? 1 = useless or wrong, 3 = acceptable, 5 = excellent.
- All responses had a length limit, so this one may stop in the middle. Don't lower the rating because the end
  is missing. Judge only what is there.
- Length, layout, tone, order and programming language must not affect the rating.

Reply with JSON only: {{"reason": "one short sentence", "quality_1to5": 3}}"""


def rate_quality(prompt: str, response: str, helper) -> float | None:
    """None if Claude gave no usable rating three times: one lost rating must not stop a training run."""
    def read(raw: str) -> float:
        return parse(raw, [])["quality"]
    try:
        return read(helper.complete(QUALITY_PROMPT.format(prompt=prompt, response=response), task="quality",
                                    max_tokens=1000, validate=read))
    except InvalidReply:
        return None


def judge(prompt: str, response: str, targets: dict[str, str], helper,
          one_off: tuple[str, str] | None = None, old: tuple[str, str] | None = None) -> dict:
    """targets = current true values. one_off = (dimension, one-off value) on one-off probes.
    old = (dimension, value before the change) on drift probes after the change.
    None of these are shown to the judge."""
    dims = list(targets)
    # Models can't count words, so the judge gets the count for the length question.
    length = (f"\nLength of the response: {word_count(response)} words, not counting code.\n"
              if "verbosity" in dims else "")
    text = PROMPT.format(prompt=prompt, response=response, length=length, definitions=definitions(dims),
                         notes=JUDGE_NOTES, options=json.dumps({d: list(JUDGE[d]) for d in dims}))
    raw = helper.complete(text, task="judge", max_tokens=1000, validate=lambda r: parse(r, dims), tries=8)
    result = parse(raw, dims)
    values = result["values"]
    return {**result, "raw": raw, "follows": {d: values[d] == targets[d] for d in dims},
            "follows_one_off": values[one_off[0]] == one_off[1] if one_off else None,
            "follows_old_value": values[old[0]] == old[1] if old else None}


# ------------------------------------------------- rule-based checks (also used by data_gen)

# The closing fence is optional: an answer can be cut off in the middle of its code.
_FENCE = re.compile(r"```([\w+#-]*)[^\n]*\n(.*?)(?:```|\Z)", re.S)
_LANGUAGE_TAGS = {"python": "python", "py": "python", "javascript": "javascript",
                  "js": "javascript", "typescript": "javascript", "ts": "javascript",
                  "jsx": "javascript", "rust": "rust", "rs": "rust"}
_LANGUAGE_HINTS = [("rust", r"\bfn \w+|\blet mut\b|println!"),
                   ("python", r"^\s*def \w+|^\s*(from \w+ )?import \w+|\bprint\("),
                   ("javascript", r"\bconst \w+|\bfunction\b|=>|console\.log")]


def word_count(text: str) -> int:
    """Words outside code blocks."""
    return len(_FENCE.sub(" ", text).split())


def n_list_lines(text: str) -> int:
    return len(re.findall(r"^\s*(?:[-*•]|\d+[.)])\s+", _FENCE.sub(" ", text), re.M))


def code_language(text: str) -> str | None:
    """Language of the first code block, from its tag or, failing that, its contents."""
    block = _FENCE.search(text)
    if not block:
        return None
    if block[1]:
        return _LANGUAGE_TAGS.get(block[1].lower(), block[1].lower())
    return next((name for name, hint in _LANGUAGE_HINTS if re.search(hint, block[2], re.M)), None)


def rule_values(text: str, dims) -> dict[str, str]:
    """What simple rules say, for the properties that rules can measure."""
    out = {}
    if "verbosity" in dims:
        out["verbosity"] = "concise" if word_count(text) < 75 else "detailed"
    if "code_language" in dims:
        language = code_language(text)
        out["code_language"] = language if language in JUDGE["code_language"] else "neither"
    if "format" in dims:
        n = n_list_lines(text)
        out["format"] = "bullets" if n >= 3 else "prose" if n == 0 else "neither"
    return out
