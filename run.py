"""Runs one user end to end.

    python3 run.py --dry-run                      # tiny run with fake models
    python3 run.py --user dev0 --part baselines   # needs a GPU and the API key: run in Colab
    python3 run.py --user dev0 --part ours_all    # trains the adapter every night, then tests it (M4)
    python3 run.py --user dev0 --part ours_rep_grader    # the same, with the one-off filter (M5, M6)
"""
from __future__ import annotations

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from pathlib import Path

import pandas as pd

from conditions import ADAPTER_FOR, PRE_CONSOLIDATION, build_context
from config import USER_SEEDS, Config, dry_run_config, user_config
from consolidation import consolidate
from data_gen import dry_run_user
from eval_gen import embedding_overlaps, training_texts
from judge import judge, rate_quality, rule_values
from llm_clients import InvalidReply, make_generator, make_models
from patterns import load_patterns
from schemas import SITUATIONS, EvalItem, TrainPrompt, load_items, load_user
from store import EpisodeStore, make_embedder, tag_situation
from text_profile import update_profile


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
        fair = list(pool.map(lambda j: rate_quality(j["item"].prompt, j["response"], helper), jobs))
    rows = []
    for j, verdict, quality in zip(jobs, verdicts, fair):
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
            "query_tag": tag_situation(item.prompt, helper) if isinstance(store, EpisodeStore) else None,
            "eval_timing": "pre" if j["condition"] in PRE_CONSOLIDATION else "post",
            "quality": verdict["quality"], "quality_ignoring_cuts": quality, "adherence": sum(follows.values()) / len(follows),
            "context_tokens": model.count_tokens(ctx.memory) if ctx.memory else 0,
            "total_prompt_tokens": model.count_prompt_tokens(j["messages"]),
            "retrieved_episode_ids": [e.episode_id for e in ctx.episodes],
            "retrieved_situations": [e.situation_pred for e in ctx.episodes],
            "n_episodes_dropped": ctx.n_dropped, "adapter": ctx.adapter,
            "prompt": item.prompt, "response": j["response"], "judge_raw": verdict["raw"],
            "is_stub": cfg.use_stubs,
        })
    return rows


def first_standard(items, per_situation: int | None):
    """The same few standard questions every time, for conditions that are slow to run."""
    if per_situation is None:
        return items
    standard = [i for i in items if i.probe_type == "standard"]
    return [i for s in SITUATIONS for i in [x for x in standard if x.situation == s][:per_situation]]


def check_teacher(examples: list[dict], day: int, profile, episodes, helper, workers: int = 8) -> None:
    """Notes which preferences the teacher's answers follow, so we can tell a bad teacher from a bad
    student. Uses the answer key, so this is only for our analysis: training never sees it."""
    true_situation = {e.episode_id: e.situation_true for e in episodes}

    def check(e: dict) -> dict:
        values = profile.values_at(day, true_situation.get(e["name"], e["situation"]))
        try:
            return judge(e["prompt"], e["target"], values, helper)["follows"]
        except InvalidReply:
            return {}       # only a note is lost, so the run goes on
    personal = [e for e in examples if e["kind"] != "anchor"]
    with ThreadPoolExecutor(workers) as pool:
        for e, follows in zip(personal, pool.map(check, personal)):
            e["follows"] = follows


TRAINING_VERSION = 1    # raise this when the training code changes, so that old adapters are not reused


class Progress:
    """Saves the adapters and all results on every test day, so a stopped Colab run can continue there.
    Adapters are big (about 130 MB each), so they stay out of the results folder that you download."""

    def __init__(self, cfg: Config, part: str, *data):
        self.folder = cfg.out_dir / "adapters" / (part or "run")
        settings = {k: v for k, v in cfg.to_dict().items() if k not in ("data_root", "output_root")}
        self.id = hashlib.sha256(json.dumps([TRAINING_VERSION, settings, *data], sort_keys=True,
                                            default=str).encode("utf-8")).hexdigest()

    def save(self, day: int, model, adapters: list[str], state: dict) -> None:
        folder = self.folder / f"day_{day:02d}"
        for a in adapters:
            model.save_adapter(a, folder)
        # Written last: a folder without this file is incomplete and gets ignored.
        (folder / "state.json").write_text(json.dumps({"id": self.id, "day": day, **state}, ensure_ascii=False),
                                           encoding="utf-8")

    def load(self, model, adapters: list[str]) -> dict | None:
        """The last saved day, if it was made with exactly the same settings and data."""
        for path in sorted(self.folder.glob("day_*/state.json"), reverse=True):
            state = json.loads(path.read_text(encoding="utf-8"))
            if state["id"] == self.id:
                for a in adapters:
                    model.load_adapter(a, path.parent)
                return state
        return None


def run_user(cfg: Config, profile, episodes, items, part: str = "", pool=(), patterns=None) -> Path:
    """Lives through every day for one user. `part` is a subfolder, so parts don't overwrite each other.
    `pool` holds the extra requests that adapters are trained on. `patterns` holds each night's list of
    patterns, for the adapters that filter one-offs."""
    model, helper = make_models(cfg)
    store = EpisodeStore(make_embedder(cfg), helper, cfg.near_tie_cos)
    writer = make_generator(cfg)[0] if "text_profile" in cfg.conditions else None
    gating = sorted({ADAPTER_FOR[c] for c in cfg.conditions if c in ADAPTER_FOR})
    pre = [c for c in cfg.conditions if c in PRE_CONSOLIDATION]
    post = [c for c in cfg.conditions if c not in PRE_CONSOLIDATION and c != "full_history"]
    few = first_standard(items, cfg.full_history_per_situation)
    shared = (episodes, store, profile, model, helper)
    results, nights, examples, profiles, done, blocked = [], [], [], {}, 0, set()
    if gating:
        # No request that is too close to a test question may be trained on (R6)
        blocked = {name for _, name, _ in embedding_overlaps(
            store.embedder, items, training_texts(episodes, pool), quiet=True)}
        print(f"{len(blocked)} training requests left out, because they are too close to a test question")
        progress = Progress(cfg, part, asdict(profile), [e.text() for e in episodes],
                            [asdict(i) for i in items], [asdict(p) for p in pool],
                            {d: [asdict(p) for p in ps] for d, ps in (patterns or {}).items()})
        if saved := progress.load(model, gating):
            done, results, nights, examples = (saved[k] for k in ("day", "results", "nights", "examples"))
            print(f"Continuing after day {done}, which was already finished", flush=True)
    for day in range(1, cfg.n_days + 1):
        today = [e for e in episodes if e.day == day]
        for ep in today:
            ep.n_tokens = model.count_tokens(ep.text())
            store.add(ep)
        if day <= done:
            for ep in today:
                ep.consolidated = True
            continue
        testing = day in cfg.checkpoints
        if testing and pre:
            results += evaluate(cfg, pre, day, items, *shared)
        if writer:
            store.profile_text = profiles[day] = update_profile(store.profile_text, today, writer,
                                                                cfg.profile_max_words)
        log, learned = consolidate(day, store, model, gating, pool, blocked, cfg,
                                   (patterns or {}).get(day, []))
        check_teacher(learned, day, profile, episodes, helper)
        nights, examples = nights + log, examples + learned
        for n in log:
            print(f"Night {day}: trained '{n['gating']}' on {n['n_examples']} answers in "
                  f"{n['gpu_seconds'] / 60:.1f} min" + (f", loss {n['loss_first']:.2f} -> {n['loss_last']:.2f}"
                                                         if n["steps"] else ""), flush=True)
        if testing:
            print(f"Day {day}: testing {len(post)} conditions", flush=True)
            results += evaluate(cfg, post, day, items, *shared)
            if "full_history" in cfg.conditions and day in cfg.full_history_days:
                print(f"Day {day}: testing full_history on {len(few)} questions", flush=True)
                results += evaluate(cfg, ["full_history"], day, few, *shared)
            if gating:
                progress.save(day, model, gating, {"results": results, "nights": nights, "examples": examples})

    out = cfg.out_dir / part
    out.mkdir(parents=True, exist_ok=True)
    (out / "config.json").write_text(json.dumps(cfg.to_dict(), indent=2), encoding="utf-8")
    pd.DataFrame(nights).to_parquet(out / "consolidation_log.parquet")
    if examples:
        (out / "training_examples.jsonl").write_text(
            "\n".join(json.dumps(e, ensure_ascii=False) for e in examples) + "\n", encoding="utf-8")
    pd.DataFrame([{"episode_id": e.episode_id, "day": e.day, "true": e.situation_true,
                   "tagged": e.situation_pred} for e in store.episodes]).to_parquet(out / "tags.parquet")
    if profiles:
        (out / "text_profiles.json").write_text(json.dumps(profiles, indent=2, ensure_ascii=False),
                                                encoding="utf-8")
    path = out / "results.parquet"
    pd.DataFrame(results).to_parquet(path)
    print(f"Helper LLM: {helper.misses} new calls, {helper.hits} from cache, ${helper.cost:.2f}"
          + (f". Profile writer: ${writer.cost:.2f}" if writer else ""))
    return path


# Each part runs on its own, so the baselines don't have to be repeated.
PARTS = {"baselines": tuple(c for c in Config.conditions if c not in ADAPTER_FOR),
         "ours_all": ("ours_all",), "ours_rep": ("ours_rep",),
         # One adapter, tested in three ways: alone, and with today's conversations in the prompt (M6)
         "ours_rep_grader": ("ours_rep_grader", "ours_rep_grader_pre", "ours_rep_grader_hybrid")}


def parse_settings(pairs: list[str]) -> dict:
    """["train_steps=50"] -> {"train_steps": 50}, with the type that setting has in config.py"""
    out = {}
    for pair in pairs:
        name, value = pair.split("=")
        kind = type(getattr(Config(), name))
        if kind not in (int, float, str):
            raise ValueError(f"{name} can't be changed from the command line")
        out[name] = kind(value)
    return out


def already_there(cfg: Config, part: str) -> str:
    """Finished parts are skipped, and results made with other settings are never replaced silently."""
    folder = cfg.out_dir / part
    if not (folder / "results.parquet").exists():
        return ""
    old, new = (json.loads(x) for x in ((folder / "config.json").read_text(encoding="utf-8"), json.dumps(cfg.to_dict())))
    changed = [k for k in new if k not in ("data_root", "output_root") and old.get(k) != new[k]]
    if not changed:
        return "already finished"
    return (f"NOT RUN. The folder holds results with other settings ({', '.join(changed)}). "
            "Add --again to replace them")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the experiment for one user.")
    parser.add_argument("--dry-run", action="store_true", help="tiny run with fake models")
    parser.add_argument("--user", choices=list(USER_SEEDS))
    parser.add_argument("--part", choices=list(PARTS), default="baselines", help="which conditions to run")
    parser.add_argument("--set", nargs="*", default=[], metavar="NAME=VALUE",
                        help="try other settings on dev0, for example train_steps=50. Saved in its own folder")
    parser.add_argument("--again", action="store_true", help="repeat a finished part and replace its results")
    parser.add_argument("--stub", action="store_true", help="fake models: free, no GPU")
    args = parser.parse_args()
    if args.user:
        if args.set and args.user != "dev0":
            parser.error("--set is only for dev0: settings are never tuned on a test user (R5)")
        extra = dict(use_stubs=True, run_name=f"{args.user}_stub") if args.stub else {}
        cfg = user_config(args.user, **extra, **parse_settings(args.set))
        cfg = replace(cfg, conditions=PARTS[args.part])
        part = "_".join([args.part, *(s.replace("=", "_") for s in args.set)])
        if not args.again and (note := already_there(cfg, part)):
            print(f"{args.user}, {part}: {note}")
            return
        profile, episodes = load_user(cfg.data_dir)
        items = load_items(cfg.data_dir / "eval_items.jsonl", EvalItem)
        pool = load_items(cfg.data_dir / "train_prompts.jsonl", TrainPrompt)
        filtered = args.part in ("ours_rep", "ours_rep_grader")
        path = run_user(cfg, profile, episodes, items, part, pool,
                        load_patterns(cfg, episodes) if filtered else None)
        print(f"Saved {len(pd.read_parquet(path))} rows in {path}")
        return
    if not args.dry_run:
        parser.error("use --dry-run or --user")
    cfg = dry_run_config()
    path = run_user(cfg, *dry_run_user(cfg.user_id))
    df = pd.read_parquet(path)
    print(df[["condition", "item_id", "probe_type", "context_tokens",
              "retrieved_episode_ids", "adapter"]].to_string(index=False))
    print(f"\nDry run OK: {len(df)} rows in {path}")
    print("Fake models were used, so the scores in this file mean nothing.")


if __name__ == "__main__":
    main()
