"""Data formats shared by every module (plan section 4)."""
from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Literal, get_args

Situation = Literal["coding", "work_email", "casual_chat", "learning", "planning"]
SITUATIONS: tuple[str, ...] = get_args(Situation)
ProbeType = Literal["standard", "one_off", "drift", "interference"]


@dataclass
class PrefDimension:
    dim_id: str
    values: list[str]
    value: str | None                 # starting value; None when conditional
    applies_to: list[Situation]
    conditional: bool = False
    value_by_situation: dict[str, str] | None = None
    drift: tuple[int, str] | None = None  # (first day of the new value, new value)

    def value_at(self, day: int, situation: str) -> str | None:
        """True value on this day in this situation; None if it doesn't apply."""
        if situation not in self.applies_to:
            return None
        if self.conditional:
            return (self.value_by_situation or {}).get(situation)
        if self.drift and day >= self.drift[0]:
            return self.drift[1]
        return self.value


@dataclass
class UserProfile:
    user_id: str
    dims: list[PrefDimension]

    def dim(self, dim_id: str) -> PrefDimension:
        return next(d for d in self.dims if d.dim_id == dim_id)

    def values_at(self, day: int, situation: str) -> dict[str, str]:
        found = {d.dim_id: d.value_at(day, situation) for d in self.dims}
        return {k: v for k, v in found.items() if v is not None}


@dataclass
class Signal:
    """Ground truth for one preference cue. Never shown to a model under test."""
    dim_id: str
    value: str
    is_one_off: bool = False
    marked: bool = False


@dataclass
class Episode:
    episode_id: str
    user_id: str
    day: int
    situation_true: Situation
    turns: list[dict]
    signals: list[Signal] = field(default_factory=list)
    situation_pred: Situation | None = None
    n_tokens: int = 0
    consolidated: bool = False
    weight: float | None = None

    def text(self) -> str:
        """The conversation only. The one way an episode may enter a prompt."""
        return "\n".join(f"{t['role'].capitalize()}: {t['content']}" for t in self.turns)


@dataclass
class Pattern:
    """Something the user keeps asking for (M5). Built from the conversations only, never the answer key."""
    pattern_id: str
    description: str                  # starts with "wants"
    evidence: list[dict] = field(default_factory=list)   # episode_id, day, situation, quote
    opposites: list[str] = field(default_factory=list)   # patterns that want the opposite
    score: float | None = None        # from the grader: 1 = lasting habit, 0 = one-time request

    @property
    def episode_ids(self) -> list[str]:
        return [e["episode_id"] for e in self.evidence]

    @property
    def count(self) -> int:
        return len(self.evidence)

    @property
    def first_day(self) -> int:
        return min(e["day"] for e in self.evidence)

    @property
    def last_day(self) -> int:
        return max(e["day"] for e in self.evidence)


@dataclass
class EvalItem:
    item_id: str
    situation: Situation
    prompt: str
    probe_type: ProbeType
    target_dims: list[str]
    one_off_ref: str | None = None    # episode_id of the one-off this probes


@dataclass
class TrainPrompt:
    """A prompt the adapter may be trained on (M4). Never used for testing."""
    prompt_id: str
    situation: Situation
    prompt: str


# ------------------------------------------------------------------ saving and loading

def save_user(folder: Path, profile: UserProfile, episodes: list[Episode]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "profile.json").write_text(json.dumps(asdict(profile), indent=2), encoding="utf-8")
    lines = [json.dumps(asdict(e), ensure_ascii=False) for e in episodes]
    (folder / "episodes.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


def save_items(path: Path, items: list) -> None:
    path.write_text("\n".join(json.dumps(asdict(i), ensure_ascii=False) for i in items) + "\n",
                    encoding="utf-8")


def load_items(path: Path, kind: type) -> list:
    return [kind(**json.loads(x)) for x in path.read_text(encoding="utf-8").split("\n") if x]


def load_user(folder: Path) -> tuple[UserProfile, list[Episode]]:
    raw = json.loads((folder / "profile.json").read_text(encoding="utf-8"))
    dims = [PrefDimension(**{**d, "drift": tuple(d["drift"]) if d["drift"] else None})
            for d in raw["dims"]]
    episodes = []
    for line in (folder / "episodes.jsonl").read_text(encoding="utf-8").split("\n"):
        if line:
            e = json.loads(line)
            episodes.append(Episode(**{**e, "signals": [Signal(**s) for s in e["signals"]]}))
    return UserProfile(raw["user_id"], dims), episodes


REVIEW_PARTS = ("quality", "conversations", "questions", "patterns")


def save_review(folder: Path, part: str, text: str) -> Path:
    """Puts one part into <folder>/review.md, the readable overview of one user, and keeps the others."""
    path = folder / "review.md"
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    parts = dict(re.findall(r"^<!-- (\w+) -->\n(.*?)(?=^<!-- \w+ -->\n|\Z)", old, re.S | re.M))
    parts[part] = text.strip() + "\n\n"
    path.write_text("".join(f"<!-- {p} -->\n{parts[p]}" for p in REVIEW_PARTS if p in parts).rstrip("\n") + "\n",
                    encoding="utf-8")
    return path
