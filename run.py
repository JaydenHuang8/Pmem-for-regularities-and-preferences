"""Runs one user end to end.   python3 run.py --dry-run"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from conditions import ADAPTER_FOR, PRE_CONSOLIDATION, build_context
from config import Config, dry_run_config
from consolidation import consolidate
from data_gen import dry_run_user
from judge import judge, rule_values
from llm_clients import make_models
from store import EpisodeStore, make_embedder


def evaluate(cfg: Config, conditions, day: int, items, episodes, store, profile, model,
             helper, judge_workers: int = 8) -> list[dict]:
    """Every condition answers every item: build all prompts, answer in batches, then judge."""
    by_id = {e.episode_id: e for e in episodes}
    jobs = []
    for item in items:
        current = profile.values_at(day, item.situation)
        one_off, one_off_seen, old = None, None, None
        if item.one_off_ref:
            source = by_id[item.one_off_ref]
            sig = next(s for s in source.signals if s.is_one_off)
            one_off, one_off_seen = (sig.dim_id, sig.value), source.day <= day
        if item.probe_type == "drift":
            drifted = next(profile.dim(d) for d in item.target_dims if profile.dim(d).drift)
            if day >= drifted.drift[0]:
                old = (drifted.dim_id, drifted.value)
        for condition in conditions:
            ctx = build_context(condition, item, day, store, profile, model, cfg)
            jobs.append({"item": item, "condition": condition, "ctx": ctx, "one_off": one_off,
                         "one_off_seen": one_off_seen, "old": old,
                         "targets": {d: current[d] for d in item.target_dims},
                         "messages": ctx.messages(item.prompt)})

    for adapter in {j["ctx"].adapter for j in jobs}:
        group = [j for j in jobs if j["ctx"].adapter == adapter]
        answers = model.generate_many([j["messages"] for j in group], cfg.max_new_tokens, adapter)
        for j, answer in zip(group, answers):
            j["response"] = answer

    with ThreadPoolExecutor(judge_workers) as pool:
        verdicts = list(pool.map(lambda j: judge(j["item"].prompt, j["response"], j["targets"],
                                                 helper, j["one_off"], j["old"]), jobs))
    rows = []
    for j, verdict in zip(jobs, verdicts):
        item, ctx, follows = j["item"], j["ctx"], verdict["follows"]
        rules = rule_values(j["response"], item.target_dims)
        dims = [d.dim_id for d in profile.dims]
        rows.append({
            "user_id": cfg.user_id, "condition": j["condition"], "day": day,
            "item_id": item.item_id, "situation": item.situation,
            "probe_type": item.probe_type, "target_dims": item.target_dims,
            **{f"follows_{d}": follows.get(d) for d in dims},
            **{f"judged_{d}": verdict["values"].get(d) for d in dims},
            **{f"rule_{d}": rules.get(d) for d in dims},
            "follows_one_off": verdict["follows_one_off"], "one_off_seen": j["one_off_seen"],
            "follows_old_value": verdict["follows_old_value"],
            "eval_timing": "pre" if j["condition"] in PRE_CONSOLIDATION else "post",
            "quality": verdict["quality"], "adherence": sum(follows.values()) / len(follows),
            "context_tokens": model.count_tokens(ctx.memory) if ctx.memory else 0,
            "total_prompt_tokens": model.count_prompt_tokens(j["messages"]),
            "retrieved_episode_ids": [e.episode_id for e in ctx.episodes],
            "retrieved_situations": [e.situation_pred for e in ctx.episodes],
            "n_episodes_dropped": ctx.n_dropped, "adapter": ctx.adapter,
            "prompt": item.prompt, "response": j["response"], "judge_raw": verdict["raw"],
            "is_stub": cfg.use_stubs,
        })
    return rows


def run_user(cfg: Config, profile, episodes, items) -> Path:
    model, helper = make_models(cfg)
    store = EpisodeStore(make_embedder(cfg), helper, cfg.near_tie_cos)
    gating = sorted({ADAPTER_FOR[c] for c in cfg.conditions if c in ADAPTER_FOR})
    pre = [c for c in cfg.conditions if c in PRE_CONSOLIDATION]
    post = [c for c in cfg.conditions if c not in PRE_CONSOLIDATION]
    shared = (items, episodes, store, profile, model, helper)
    results, nights = [], []
    for day in range(1, cfg.n_days + 1):
        for ep in (e for e in episodes if e.day == day):
            ep.n_tokens = model.count_tokens(ep.text())
            store.add(ep)
        if day in cfg.checkpoints:
            results += evaluate(cfg, pre, day, *shared)
        nights += consolidate(day, store, model, gating)
        if day in cfg.checkpoints:
            results += evaluate(cfg, post, day, *shared)

    cfg.out_dir.mkdir(parents=True, exist_ok=True)
    (cfg.out_dir / "config.json").write_text(json.dumps(cfg.to_dict(), indent=2), encoding="utf-8")
    pd.DataFrame(nights).to_parquet(cfg.out_dir / "consolidation_log.parquet")
    path = cfg.out_dir / "results.parquet"
    pd.DataFrame(results).to_parquet(path)
    print(f"Helper LLM: {helper.misses} new calls, {helper.hits} from cache")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="tiny run with fake models")
    if not parser.parse_args().dry_run:
        parser.error("only --dry-run works so far; full runs for real users arrive in M3")
    cfg = dry_run_config()
    path = run_user(cfg, *dry_run_user(cfg.user_id))
    df = pd.read_parquet(path)
    print(df[["condition", "item_id", "probe_type", "context_tokens",
              "retrieved_episode_ids", "adapter"]].to_string(index=False))
    print(f"\nDry run OK: {len(df)} rows in {path}")
    print("Fake models were used, so the scores in this file mean nothing.")


if __name__ == "__main__":
    main()
