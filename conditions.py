"""Builds what each condition puts in the prompt (plan section 10)."""
from __future__ import annotations

from dataclasses import dataclass, field

from catalog import PROFILE_PHRASES, PROFILE_SITUATIONS
from config import Config
from schemas import Episode, EvalItem, UserProfile

SYSTEM = "You are a helpful assistant."
HISTORY_INTRO = ("These are past conversations with this user. "
                 "Answer the new request the way this user would want.")
REMINDER = "\n\n(Answer the way this user would want, based on what you know about them.)"
# condition -> adapter name (the rep and rep_grader adapters themselves arrive in M5)
ADAPTER_FOR = {"ours_all": "all", "ours_rep": "rep", "ours_rep_grader": "rep_grader",
               "ours_rep_grader_pre": "rep_grader", "ours_rep_grader_hybrid": "rep_grader"}
# Evaluated just BEFORE the night's consolidation, while today's episodes are still in the
# buffer. Afterwards the buffer is empty and the hybrid would equal the main method.
# "_pre" is the adapter-only comparison for the hybrid at that same moment.
PRE_CONSOLIDATION = {"ours_rep_grader_pre", "ours_rep_grader_hybrid"}


@dataclass
class Context:
    """Everything a condition contributes, kept so it can be logged (R2)."""
    memory: str = ""
    episodes: list[Episode] = field(default_factory=list)
    adapter: str | None = None
    n_dropped: int = 0
    reminder: bool = False

    def messages(self, prompt: str) -> list[dict]:
        system = SYSTEM + ("\n\n" + self.memory if self.memory else "")
        return [{"role": "system", "content": system},
                {"role": "user", "content": prompt + (REMINDER if self.reminder else "")}]


def format_episode(ep: Episode, model, max_tokens: int | None = None) -> str:
    text = ep.text() if max_tokens is None else model.truncate(ep.text(), max_tokens)
    return f"Past conversation (day {ep.day}):\n{text}"


def history_text(episodes: list[Episode], model, max_tokens: int | None = None) -> str:
    if not episodes:
        return ""
    return "\n\n".join([HISTORY_INTRO] + [format_episode(e, model, max_tokens) for e in episodes])


def fit_history(episodes: list[Episode], model, budget: int) -> tuple[list[Episode], int]:
    """Oldest-to-newest history, dropping the oldest until it fits the budget."""
    kept = sorted(episodes, key=lambda e: e.day)
    total = len(kept)
    while kept and model.count_tokens(history_text(kept, model)) > budget:
        kept.pop(0)
    return kept, total - len(kept)


def profile_text(profile: UserProfile, day: int, flipped: bool = False) -> str:
    """The true profile in plain words. flipped=True makes every preference wrong."""
    lines = ["This user's preferences:"]
    for situation, when in PROFILE_SITUATIONS.items():
        values = profile.values_at(day, situation)
        if flipped:
            for d, v in values.items():
                options = profile.dim(d).values
                values[d] = options[(options.index(v) + 1) % len(options)]
        if values:
            lines.append(f"- {when}: " + "; ".join(PROFILE_PHRASES[d][v] for d, v in values.items()) + ".")
    return "\n".join(lines)


def build_context(condition: str, item: EvalItem, day: int, store, profile: UserProfile,
                  model, cfg: Config) -> Context:
    if condition.endswith("_reminder"):     # only for choosing the base model (M2)
        ctx = build_context(condition.removesuffix("_reminder"), item, day, store, profile, model, cfg)
        ctx.reminder = True
        return ctx
    if condition == "no_memory":
        return Context()
    if condition in ("retrieval", "retrieval_unfiltered"):
        eps = store.retrieve(item.prompt, cfg.retrieval_k, filtered=condition == "retrieval")
        return Context(history_text(eps, model, cfg.episode_max_tokens), eps)
    if condition == "full_history":
        budget = cfg.context_limit - cfg.context_reserve
        eps, dropped = fit_history(store.episodes, model, budget)
        return Context(history_text(eps, model), eps, n_dropped=dropped)
    if condition == "text_profile":
        return Context("What you know about this user:\n" + store.profile_text if store.profile_text else "")
    if condition in ("same_situation_history", "same_situation_no_one_offs"):
        # The teacher's ceiling: up to 6,000 tokens of conversations from this situation, close to
        # what it sees in M4. Uses the true situation, so tagging mistakes don't lower the ceiling.
        # The second one leaves out every conversation with a one-off, using the answer key: what a
        # perfect filter could achieve, and so the most that gating (H2) can gain.
        same = [e for e in store.episodes if e.situation_true == item.situation
                and not (condition.endswith("no_one_offs") and any(s.is_one_off for s in e.signals))]
        eps, dropped = fit_history(same, model, cfg.teacher_budget)
        return Context(history_text(eps, model), eps, n_dropped=dropped)
    if condition == "oracle_profile":
        return Context(profile_text(profile, day))
    if condition == "wrong_profile":    # only for checking the judge (M2)
        return Context(profile_text(profile, day, flipped=True))
    if condition == "ours_rep_grader_hybrid":
        eps = store.retrieve(item.prompt, cfg.hybrid_k, pool=store.buffer)
        return Context(history_text(eps, model, cfg.episode_max_tokens), eps,
                       adapter=ADAPTER_FOR[condition])
    if condition in ADAPTER_FOR:
        return Context(adapter=ADAPTER_FOR[condition])
    raise NotImplementedError(f"Condition '{condition}' arrives in a later milestone")
