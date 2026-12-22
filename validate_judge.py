"""Can the judge be trusted? (plan section 7, milestone M2)

    python3 validate_judge.py --user dev0             # needs a GPU and the API key: run in Colab
    python3 validate_judge.py --user dev0 --score     # after labeling: compares the judge with you

Qwen answers every test question three times: with no memory, with the true profile in the prompt,
and with a deliberately wrong profile. If the judge works, the true profile scores far higher.
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

import pandas as pd

from config import USER_SEEDS, Config, user_config
from label_page import label_page
from llm_clients import make_models
from metrics import by_dimension, paired_difference
from run import evaluate
from schemas import EvalItem, load_items, load_user

CONDITIONS = ("no_memory", "oracle_profile", "wrong_profile")
MIN_GAP = 0.30        # oracle_profile minus no_memory
MIN_AGREEMENT = 0.80  # judge vs Jayden
N_LABELS = 30


def folder(cfg: Config) -> Path:
    return cfg.out_dir / "judge_check"


def table(df: pd.DataFrame, header: str, order=None) -> list[str]:
    df = df[[c for c in order if c in df.columns]] if order else df
    lines = [f"| {header} | " + " | ".join(map(str, df.columns)) + " |", "|---" * (len(df.columns) + 1) + "|"]
    for name, row in df.iterrows():
        lines.append(f"| {name} | " + " | ".join("" if pd.isna(v) else f"{v:.2f}" for v in row) + " |")
    return lines


def rule_agreement(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Judge vs simple rules, for the preferences that rules can measure."""
    stats, differ = {}, []
    for dim in ("verbosity", "code_language", "format"):
        rows = df[df[f"judged_{dim}"].notna() & df[f"rule_{dim}"].notna()] if f"rule_{dim}" in df else df[:0]
        if len(rows):
            same = rows[f"judged_{dim}"] == rows[f"rule_{dim}"]
            stats[dim] = {"agreement": same.mean(), "answers": len(rows)}
            differ += [{"item": r.item_id, "condition": r.condition, "dim": dim,
                        "judge": r[f"judged_{dim}"], "rule": r[f"rule_{dim}"]} for _, r in rows[~same].iterrows()]
    return pd.DataFrame(stats).T, pd.DataFrame(differ)


def pick_for_labeling(df: pd.DataFrame, seed: int, n: int = N_LABELS) -> list[dict]:
    """Spread over preferences, then over conditions and the values the judge gave."""
    rng = random.Random(seed)
    dims = [c.removeprefix("judged_") for c in df.columns if c.startswith("judged_") and df[c].notna().any()]
    pools = {d: [] for d in dims}
    for d in dims:
        groups: dict[tuple, list] = {}
        for _, r in df[df[f"judged_{d}"].notna()].iterrows():
            groups.setdefault((r[f"judged_{d}"], r["condition"]), []).append(r)
        lists = [groups[k] for k in sorted(groups)]
        rng.shuffle(lists)
        for g in lists:
            rng.shuffle(g)
        while any(lists):       # take one from each group in turn
            pools[d] += [g.pop() for g in lists if g]
    chosen = []
    while len(chosen) < n and any(pools.values()):
        for d in dims:
            if pools[d] and len(chosen) < n:
                r = pools[d].pop(0)
                chosen.append({"id": f"{r['item_id']}|{r['condition']}|{d}", "dim": d, "prompt": r["prompt"],
                               "response": r["response"], "judge": r[f"judged_{d}"]})
    rng.shuffle(chosen)
    for i, c in enumerate(chosen):      # plain numbers, so the page doesn't reveal the condition
        c["source"], c["id"] = c["id"], f"L{i + 1:02d}"
    return chosen


def length_notes(episodes, model) -> list[str]:
    """M1 used characters to keep cues inside retrieval's 400-token cut. Check with real tokens."""
    to_cue = [model.count_tokens("\n".join(f"{t['role'].capitalize()}: {t['content']}" for t in e.turns[:3]))
              for e in episodes]
    total = sum(model.count_tokens(e.text()) for e in episodes)
    late = sum(n > 400 for n in to_cue)
    return [f"- Conversations whose hint is past the 400-token cut: {late} of {len(episodes)} "
            f"(longest: {max(to_cue)} tokens)", f"- All conversations together: {total} tokens"]


def write_report(cfg: Config, df: pd.DataFrame, extra: list[str]) -> bool:
    gap, lo, hi = paired_difference(df, "oracle_profile", "no_memory")
    drop, dlo, dhi = paired_difference(df, "wrong_profile", "no_memory")
    ok_gap, ok_wrong = gap >= MIN_GAP, drop <= 0
    mean = df.groupby("condition")[["adherence", "quality"]].mean().T
    rules, differ = rule_agreement(df)
    out = [f"# Judge check: {cfg.user_id}, day {df['day'].iloc[0]}", ""]
    if cfg.use_stubs:
        out += ["> Fake models were used. The numbers mean nothing.", ""]
    out += ["| Check | Result | Detail |", "|---|---|---|",
            f"| True profile beats no memory by at least {MIN_GAP:.2f} | {'pass' if ok_gap else 'FAIL'} | "
            f"{gap:+.2f} (95% interval {lo:+.2f} to {hi:+.2f}) |",
            f"| Wrong profile is no better than no memory | {'pass' if ok_wrong else 'FAIL'} | "
            f"{drop:+.2f} (95% interval {dlo:+.2f} to {dhi:+.2f}) |",
            f"| Judge agrees with Jayden on at least {MIN_AGREEMENT:.0%} | waiting | label the answers in "
            "`label_answers.html`, then run `--score` |", "",
            f"{df['item_id'].nunique()} questions, {len(df)} answers.", "",
            "## Overall", "", *table(mean, "", CONDITIONS), "",
            "## Share of answers that follow each preference", "",
            "Where `no_memory` is already high, there is little room for any memory system to do better.", "",
            *table(by_dimension(df), "preference", CONDITIONS), "",
            "## By situation", "",
            *table(df.pivot_table(index="situation", columns="condition", values="adherence"), "situation",
                   CONDITIONS), "",
            "## Judge vs simple rules", "", *table(rules, "preference"), ""]
    if len(differ):
        out += ["Where they differ:", "", "| question | condition | preference | judge | rule |", "|---|---|---|---|---|",
                *[f"| {r.item} | {r.condition} | {r.dim} | {r.judge} | {r.rule} |" for r in differ.itertuples()], ""]
    out += ["## Lengths", "", *extra, "", "## Example answers", ""]
    seen = df[df["probe_type"] == "standard"].drop_duplicates(["situation", "condition"])
    for _, r in seen.sort_values(["situation", "condition"]).iterrows():
        judged = ", ".join(f"{d} = {r[f'judged_{d}']}" for d in r["target_dims"])
        out += [f"### {r['situation']}, {r['condition']}", "", f"**Request:** {r['prompt']}", "",
                "````text", r["response"], "````", "", f"Judge: {judged}, quality {r['quality']:.0f}", ""]
    (folder(cfg) / "report.md").write_text("\n".join(out), encoding="utf-8")
    end = out.index("Where they differ:") if len(differ) else out.index("## Lengths")
    print("\n".join(out[out.index("## Overall"):end]))
    if len(differ):
        print(f"{len(differ)} differences between judge and rules, listed in report.md\n")
    print("\n".join(extra))
    print(f"\nTrue profile minus no memory: {gap:+.2f} (needs {MIN_GAP:+.2f}): {'pass' if ok_gap else 'FAIL'}")
    print(f"Wrong profile minus no memory: {drop:+.2f} (needs 0 or less): {'pass' if ok_wrong else 'FAIL'}")
    return ok_gap and ok_wrong


def score_labels(cfg: Config) -> bool:
    here = folder(cfg)
    if not (here / "my_labels.csv").exists():
        sys.exit(f"Put my_labels.csv (saved from label_answers.html) into {here}")
    both = pd.read_csv(here / "my_labels.csv").merge(pd.read_csv(here / "judge_answers.csv"), on="id")
    both["same"] = both["label"] == both["judge"]
    share = both["same"].mean()
    ok = share >= MIN_AGREEMENT and len(both) >= N_LABELS
    out = [f"# Judge vs Jayden: {cfg.user_id}", "",
           f"**Agreement: {both['same'].sum()} of {len(both)} ({share:.0%}). Needed: {MIN_AGREEMENT:.0%} of "
           f"{N_LABELS}. {'Pass' if ok else 'Not passed'}.**", "", "| preference | agree | labeled |", "|---|---|---|",
           *[f"| {d} | {g['same'].sum()} | {len(g)} |" for d, g in both.groupby("dim")], ""]
    if not both["same"].all():
        out += ["Where you and the judge differ:", "", "| label | source | you | judge |", "|---|---|---|---|",
                *[f"| {r.id} | {r.source} | {r.label} | {r.judge} |" for r in both[~both["same"]].itertuples()], ""]
    (here / "agreement.md").write_text("\n".join(out).replace("|oracle", " / oracle").replace(
        "|wrong", " / wrong").replace("|no_memory", " / no_memory"), encoding="utf-8")
    print("\n".join(out))
    return ok


def main() -> None:
    parser = argparse.ArgumentParser(description="Check whether the judge can be trusted.")
    parser.add_argument("--user", choices=list(USER_SEEDS), default="dev0")
    parser.add_argument("--stub", action="store_true", help="fake models: free, no GPU")
    parser.add_argument("--score", action="store_true", help="compare the judge with your labels")
    args = parser.parse_args()
    cfg = user_config(args.user)
    if args.stub:
        cfg = user_config(args.user, use_stubs=True, run_name=f"{args.user}_stub")
    if args.score:
        score_labels(cfg)
        return
    if not (cfg.data_dir / "eval_items.jsonl").exists():
        sys.exit("No test questions yet. Run eval_gen.py first.")
    profile, episodes = load_user(cfg.data_dir)
    items = load_items(cfg.data_dir / "eval_items.jsonl", EvalItem)
    model, helper = make_models(cfg)
    day = cfg.checkpoints[-1]
    print(f"{len(items)} questions x {len(CONDITIONS)} conditions. If it stops, run it again: "
          "finished answers are saved.")
    df = pd.DataFrame(evaluate(cfg, CONDITIONS, day, items, episodes, None, profile, model, helper))
    folder(cfg).mkdir(parents=True, exist_ok=True)
    df.to_parquet(folder(cfg) / "results.parquet")
    chosen = pick_for_labeling(df, cfg.seed)
    (folder(cfg) / "label_answers.html").write_text(label_page(chosen, cfg.run_name), encoding="utf-8")
    pd.DataFrame(chosen)[["id", "dim", "source", "judge"]].to_csv(folder(cfg) / "judge_answers.csv", index=False)
    write_report(cfg, df, length_notes(episodes, model))
    print(f"Judge: {helper.misses} new calls, {helper.hits} from cache. Cost: ${helper.cost:.2f}")
    print(f"Files are in {folder(cfg)}")


if __name__ == "__main__":
    main()
