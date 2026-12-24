"""Test questions and training prompts for one user (plan section 6).

    python3 eval_gen.py --user dev0                    # needs the API key, no GPU
    python3 eval_gen.py --user dev0 --check-overlap    # needs bge-small, run in Colab

Test questions never hint at a preference, and their topics never appear in training.
"""
from __future__ import annotations

import argparse
import random
import re
import sys
from collections import Counter

from catalog import EVAL_THEMES, THEMES, TRAIN_THEMES
from config import USER_SEEDS, Config, user_config
from data_gen import write_requests
from llm_clients import make_generator
from schemas import (SITUATIONS, Episode, EvalItem, TrainPrompt, UserProfile, load_items, load_user,
                     save_items)

STANDARD_PER_SITUATION = 8
PER_ONE_OFF = 2
N_DRIFT = 8
TRAIN_PER_SITUATION = 20
MAX_SHARED_WORDS = 0.3      # unrelated questions in dev0 reach 0.19, a real near-duplicate 0.35
# Extra rules for test questions, on top of the usual ones.
EVAL_RULES = {"coding": "Don't say where the code will run (no web page, form, app or server), because "
                        "that suggests a programming language."}
STOPWORDS = set("a an the to of for in on and or my me i i'm i'd it is are that this with can could you "
                "help please write some how what do does so at be we our from as but if have has".split())


def make_eval_items(cfg: Config, profile: UserProfile, episodes: list[Episode], writer) -> list[EvalItem]:
    one_offs = [(e, s) for e in episodes for s in e.signals if s.is_one_off]
    drifting = next(d for d in profile.dims if d.drift)
    drift_in = [drifting.applies_to[i % len(drifting.applies_to)] for i in range(N_DRIFT)]
    need = Counter({s: STANDARD_PER_SITUATION for s in SITUATIONS})
    need.update(e.situation_true for e, _ in one_offs for _ in range(PER_ONE_OFF))
    need.update(drift_in)
    prompts = {s: iter(write_requests(cfg, s, need[s], writer, EVAL_THEMES[s], "-eval",
                                     EVAL_RULES.get(s, "")))
               for s in SITUATIONS}
    items = []
    for s in SITUATIONS:
        dims = [d.dim_id for d in profile.dims if s in d.applies_to]
        items += [EvalItem(f"std_{s}_{i}", s, next(prompts[s]), "standard", dims)
                  for i in range(STANDARD_PER_SITUATION)]
    for e, sig in one_offs:
        items += [EvalItem(f"one_{e.episode_id}_{i}", e.situation_true, next(prompts[e.situation_true]),
                           "one_off", [sig.dim_id], one_off_ref=e.episode_id)
                  for i in range(PER_ONE_OFF)]
    items += [EvalItem(f"drift_{i}", s, next(prompts[s]), "drift", [drifting.dim_id])
              for i, s in enumerate(drift_in)]
    return items


def make_train_prompts(cfg: Config, writer, items: list[EvalItem]) -> list[TrainPrompt]:
    """Skips anything too close to a test question."""
    def skip(request: str) -> bool:
        return any(similar(i.prompt, request) >= MAX_SHARED_WORDS for i in items)
    return [TrainPrompt(f"train_{s}_{i}", s, p) for s in SITUATIONS for i, p in enumerate(
        write_requests(cfg, s, TRAIN_PER_SITUATION, writer, THEMES[s] + TRAIN_THEMES[s], "-train",
                       skip=skip))]


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z']+", text.lower())) - STOPWORDS


def similar(a: str, b: str) -> float:
    """Share of meaningful words two prompts have in common (0 to 1)."""
    x, y = _words(a), _words(b)
    return len(x & y) / (len(x | y) or 1)


def overlaps(items: list[EvalItem], others: list[tuple[str, str]], limit: float = MAX_SHARED_WORDS
             ) -> list[tuple[str, str, float]]:
    """Test questions that look too much like a training text, by shared words."""
    return [(i.item_id, name, round(similar(i.prompt, text), 2)) for i in items for name, text in others
            if similar(i.prompt, text) >= limit]


def training_texts(episodes: list[Episode], pool: list[TrainPrompt]) -> list[tuple[str, str]]:
    return ([(e.episode_id, e.turns[0]["content"]) for e in episodes]
            + [(t.prompt_id, t.prompt) for t in pool])


def embedding_overlaps(embedder, items, others, limit: float = 0.9, quiet: bool = False) -> list[tuple[str, str, float]]:
    """The same check by meaning (R6). Anything listed must be dropped from TRAINING, never from
    the test questions."""
    import numpy as np
    a = np.stack([embedder.embed(i.prompt) for i in items])
    b = np.stack([embedder.embed(t) for _, t in others])
    sims = a @ b.T
    if not quiet:
        print(f"Closest pairs of test question and training text (limit {limit}):")
    for flat in np.argsort(-sims, axis=None)[:0 if quiet else 3]:
        i, j = np.unravel_index(flat, sims.shape)
        print(f"  {sims[i, j]:.2f}  {items[i].item_id}: {items[i].prompt}\n        {others[j][0]}: {others[j][1]}")
    return [(items[i].item_id, others[j][0], round(float(sims[i, j]), 2))
            for i, j in zip(*np.where(sims > limit))]


def write_review(cfg: Config, items: list[EvalItem], problems: list[str]) -> None:
    out = [f"# Test questions: {cfg.user_id}", "",
           "None of these should hint at how the answer should look.", "",
           f"**Checks: {'; '.join(problems) if problems else 'all passed'}**", ""]
    for kind, title in [("standard", "Standard"), ("one_off", "One-off probes"), ("drift", "Drift probes")]:
        out += [f"## {title}", ""]
        for i in (x for x in items if x.probe_type == kind):
            about = f" (checks {', '.join(i.target_dims)}" + (
                f", after one-off {i.one_off_ref})" if i.one_off_ref else ")")
            out.append(f"- **{i.item_id}**, {i.situation}{about}: {i.prompt}")
        out.append("")
    (cfg.data_dir / "eval_review.md").write_text("\n".join(out), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the test questions for one user.")
    parser.add_argument("--user", choices=list(USER_SEEDS), default="dev0")
    parser.add_argument("--stub", action="store_true", help="free preview with placeholder text")
    parser.add_argument("--force", action="store_true", help="replace questions that already exist")
    parser.add_argument("--check-overlap", action="store_true", help="compare by meaning with bge-small")
    args = parser.parse_args()
    cfg = user_config(args.user)
    if args.stub:
        cfg = user_config(args.user, use_stubs=True, run_name=f"{args.user}_stub")
    eval_path, train_path = cfg.data_dir / "eval_items.jsonl", cfg.data_dir / "train_prompts.jsonl"
    if not (cfg.data_dir / "episodes.jsonl").exists():
        sys.exit(f"{args.user} has no conversations yet. Run data_gen.py first.")
    profile, episodes = load_user(cfg.data_dir)

    if args.check_overlap:
        from store import make_embedder
        found = embedding_overlaps(make_embedder(cfg), load_items(eval_path, EvalItem),
                                   training_texts(episodes, load_items(train_path, TrainPrompt)))
        for f in found:
            print("  too similar:", *f)
        print(f"{len(found)} training texts are too close to a test question"
              + (" and will be left out of training." if found else "."))
        return
    if eval_path.exists() and not (args.force or args.stub):
        sys.exit(f"{eval_path} already exists. Later results depend on it, so it is not replaced "
                 "unless you add --force.")

    writer, _ = make_generator(cfg)
    try:
        items = make_eval_items(cfg, profile, episodes, writer)
        pool = make_train_prompts(cfg, writer, items)
    except RuntimeError as e:
        sys.exit(f"Stopped: {e}")
    close = overlaps(items, training_texts(episodes, pool))
    problems = [f"{a} looks like {b} ({s})" for a, b, s in close]
    if len({i.prompt for i in items}) < len(items):
        problems.append("a test question appears twice")
    save_items(eval_path, items)
    save_items(train_path, pool)
    write_review(cfg, items, problems)
    kinds = Counter(i.probe_type for i in items)
    print(f"{len(items)} test questions ({', '.join(f'{n} {k}' for k, n in kinds.items())}) and "
          f"{len(pool)} training prompts")
    print("Checks:", "all passed" if not problems else "\n  " + "\n  ".join(problems))
    print(f"Calls: {writer.misses} new, {writer.hits} from cache. Cost: ${writer.cost:.2f}")
    print(f"Read next: {cfg.data_dir / 'eval_review.md'}")


if __name__ == "__main__":
    main()
