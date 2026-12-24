"""Nightly consolidation (plan section 9): the model that sees the history teaches the adapter.

Every night, for every adapter:
1. Pick requests: about today's situations, about earlier ones (replay), and some that have nothing
   to do with this user (anchors, which protect the model's normal behaviour).
2. The teacher answers them: plain Qwen with past conversations from the same situation in its prompt.
3. The student, Qwen with the adapter, learns to give the same answers without seeing any history.

Nothing here may look at the answer key. Patterns, the grader and the other gating modes arrive in M5.
"""
from __future__ import annotations

import random
from collections import Counter

from catalog import ANCHORS
from conditions import Context, fit_history, history_text
from config import Config
from schemas import Episode, TrainPrompt


def gating_weights(mode: str, episodes: list[Episode]) -> dict[str, float]:
    """How likely the teacher is to see each conversation (0 to 1)."""
    if mode == "all":
        return {e.episode_id: 1.0 for e in episodes}
    raise NotImplementedError(f"Gating '{mode}' arrives in M5")


def pick_requests(day: int, store, pool: list[TrainPrompt], blocked: set[str], cfg: Config) -> list[dict]:
    """Tonight's requests. Every adapter gets the same ones."""
    rng = random.Random(f"{cfg.seed}-requests-{day}")
    today, earlier = store.buffer, [e for e in store.episodes if e.consolidated]
    n_anchor = round(cfg.anchor_share * cfg.train_examples)
    n_replay = round(cfg.replay_share * cfg.train_examples) if earlier else 0
    n_new = cfg.train_examples - n_anchor - n_replay

    def own(episodes):      # what the user asked at the start of these conversations
        return [{"name": e.episode_id, "situation": e.situation_pred, "prompt": e.turns[0]["content"]}
                for e in episodes if e.episode_id not in blocked]
    unused: dict[str, list[dict]] = {}
    for p in pool:
        if p.prompt_id not in blocked:
            unused.setdefault(p.situation, []).append(
                {"name": p.prompt_id, "situation": p.situation, "prompt": p.prompt})

    def take(situations: list[str], n: int) -> list[dict]:
        """n requests nobody used tonight, going round the situations in turn."""
        for s in sorted(unused):
            rng.shuffle(unused[s])
        situations, picked = rng.sample(situations, len(situations)), []
        while len(picked) < n and any(unused.get(s) for s in situations):
            for s in situations:
                if len(picked) < n and unused.get(s):
                    picked.append(unused[s].pop())
        return picked

    new = own(today)[:n_new]
    new += take([e.situation_pred for e in today], n_new - len(new))    # busy situations get more
    for r in own(earlier):
        unused.setdefault(r["situation"], []).append(r)
    # On a day with only one or two situations, requests can run out. Replay fills the gap.
    replay = take(sorted({e.situation_pred for e in earlier}), n_replay + n_new - len(new))
    anchors = [{"name": f"anchor_{i}", "situation": None, "prompt": ANCHORS[i]}
               for i in rng.sample(range(len(ANCHORS)), n_anchor)]
    return ([{**r, "kind": "new"} for r in new] + [{**r, "kind": "replay"} for r in replay]
            + [{**r, "kind": "anchor"} for r in anchors])


def ask_teacher(day: int, requests: list[dict], weights: dict[str, float], store, model,
                cfg: Config) -> list[dict]:
    """Adds the teacher's answer to every request."""
    prompts, seen = [], []
    for i, r in enumerate(requests):
        # Each conversation is included with a probability equal to its weight. The draws are the same
        # for every adapter, so only the weights make a difference between them.
        draw = random.Random(f"{cfg.seed}-episodes-{day}-{i}")
        shown = [e for e in store.episodes if draw.random() < weights[e.episode_id]
                 and e.situation_pred == r["situation"]]        # anchors have no situation: no history
        shown, _ = fit_history(shown, model, cfg.teacher_budget)
        seen.append([e.episode_id for e in shown])
        prompts.append(Context(history_text(shown, model)).messages(r["prompt"]))
    answers = model.sample_many(prompts, cfg.teacher_max_tokens, cfg.teacher_temperature, cfg.seed)
    return [{"day": day, **r, "teacher_saw": s, "target": text, "finished": finished}
            for r, s, (text, finished) in zip(requests, seen, answers)]


def consolidate(day: int, store, model, gating_modes: list[str], pool: list[TrainPrompt], blocked: set[str],
                cfg: Config) -> tuple[list[dict], list[dict]]:
    """Trains every adapter on today. Returns (log rows, training examples)."""
    if not store.buffer or not gating_modes:
        return [], []
    log, everything = [], []
    requests = pick_requests(day, store, pool, blocked, cfg)
    for mode in gating_modes:
        examples = ask_teacher(day, requests, gating_weights(mode, store.episodes), store, model, cfg)
        stats = model.train_adapter(
            mode, [(Context().messages(e["prompt"]), e["target"], e["finished"]) for e in examples],
            cfg, seed=cfg.seed * 1000 + day)
        kinds = Counter(e["kind"] for e in examples)
        log.append({"day": day, "gating": mode, "n_examples": len(examples),
                    **{f"n_{k}": kinds[k] for k in ("new", "replay", "anchor")},
                    "teacher_tokens": sum(model.count_tokens(e["target"]) for e in examples),
                    "answers_cut_off": sum(not e["finished"] for e in examples) / len(examples), **stats})
        everything += [{"gating": mode, **e} for e in examples]
    for ep in store.buffer:
        ep.consolidated = True      # copied into the weights, never deleted (R4)
    return log, everything
