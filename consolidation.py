"""Nightly consolidation (plan section 9).

M0 is the smallest version that exercises the wiring: teacher answers today's requests with
history in context, the adapter 'trains' on them, episodes are flagged. The real training
mix and training loop arrive in M4; patterns, the grader and gating in M5.
"""
from __future__ import annotations

from conditions import SYSTEM, Context, fit_history, history_text

TEACHER_BUDGET = 6000
IMPLEMENTED_GATING = {"all"}   # "rep" and "rep_grader" arrive in M5


def build_examples(today, store, model) -> tuple[list[dict], int]:
    eps, _ = fit_history(store.episodes, model, TEACHER_BUDGET)
    memory, examples, teacher_tokens = history_text(eps, model), [], 0
    for ep in today:
        request = ep.turns[0]["content"]
        target = model.generate(Context(memory).messages(request), 300)   # sees the history
        teacher_tokens += model.count_tokens(target)
        examples.append({"messages": [{"role": "system", "content": SYSTEM},
                                      {"role": "user", "content": request}],  # does not
                         "target": target})
    return examples, teacher_tokens


def consolidate(day: int, store, model, gating_modes: list[str]) -> list[dict]:
    today = store.buffer
    if not today or not gating_modes:
        return []
    log = []
    for mode in gating_modes:
        if mode not in IMPLEMENTED_GATING:
            raise NotImplementedError(f"Gating '{mode}' arrives in M5")
        examples, teacher_tokens = build_examples(today, store, model)
        stats = model.train_adapter(mode, examples)
        log.append({"day": day, "gating": mode, "n_examples": len(examples),
                    "teacher_tokens": teacher_tokens, **stats})
    for ep in today:
        ep.consolidated = True   # copied into the weights, never deleted (R4)
    return log
