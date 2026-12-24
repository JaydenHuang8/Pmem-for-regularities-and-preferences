"""Episode store: situation tags, embeddings, filtered retrieval (plan section 8)."""
from __future__ import annotations

import re

import numpy as np

from config import Config
from llm_clients import stable_int
from schemas import SITUATIONS, Episode


class StubEmbedder:
    """Hashed bag of words: texts that share words get similar vectors."""

    def embed(self, text: str) -> np.ndarray:
        v = np.zeros(256)
        for word in re.findall(r"\w+", text.lower()):
            v[stable_int(word) % 256] += 1
        return v / (np.linalg.norm(v) or 1.0)


class BgeEmbedder:
    def __init__(self, name: str):
        from sentence_transformers import SentenceTransformer
        self.model = SentenceTransformer(name)

    def embed(self, text: str) -> np.ndarray:
        return self.model.encode(text, normalize_embeddings=True)


def make_embedder(cfg: Config):
    return StubEmbedder() if cfg.use_stubs else BgeEmbedder(cfg.embed_model)


TAG_PROMPT = """Classify the text into exactly one situation: {options}.
Reply with the situation name only.

<text>
{text}
</text>"""


def tag_situation(text: str, helper) -> str:
    def check(reply: str) -> None:
        if reply.strip() not in SITUATIONS:
            raise ValueError(f"unknown situation: {reply!r}")
    prompt = TAG_PROMPT.format(options=", ".join(SITUATIONS), text=text)
    return helper.complete(prompt, task="tag", max_tokens=20, validate=check, tries=8).strip()


class EpisodeStore:
    """Holds every episode forever. Consolidation only sets a flag (R4)."""

    def __init__(self, embedder, helper, near_tie_cos: float = 0.02):
        self.embedder, self.helper, self.near_tie = embedder, helper, near_tie_cos
        self.episodes: list[Episode] = []
        self.profile_text = ""      # for the text_profile condition, updated nightly
        self._emb: dict[str, np.ndarray] = {}

    def add(self, ep: Episode) -> None:
        ep.situation_pred = tag_situation(ep.text(), self.helper)
        self._emb[ep.episode_id] = self.embedder.embed(ep.text())
        self.episodes.append(ep)

    @property
    def buffer(self) -> list[Episode]:
        return [e for e in self.episodes if not e.consolidated]

    def retrieve(self, query: str, k: int, pool: list[Episode] | None = None,
                 filtered: bool = True) -> list[Episode]:
        """Most similar episodes. filtered=True keeps the query's situation only (R1)."""
        candidates = list(self.episodes if pool is None else pool)
        if filtered:
            situation = tag_situation(query, self.helper)
            candidates = [e for e in candidates if e.situation_pred == situation]
        q = self.embedder.embed(query)
        score = {e.episode_id: float(q @ self._emb[e.episode_id]) for e in candidates}
        picked: list[Episode] = []
        while candidates and len(picked) < k:
            best = max(score[e.episode_id] for e in candidates)
            ties = [e for e in candidates if best - score[e.episode_id] <= self.near_tie]
            choice = max(ties, key=lambda e: (e.day, score[e.episode_id]))  # newer wins near-ties
            picked.append(choice)
            candidates.remove(choice)
        return picked
