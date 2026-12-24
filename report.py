"""Result tables for one user. Every function returns a DataFrame, for display in the notebook."""
from __future__ import annotations

import json

import pandas as pd

from config import Config, user_config
from consolidation import gating_weights
from metrics import auroc, by_dimension, one_off_application_rate, paired_difference, stale_rate
from patterns import load_patterns
from schemas import load_user

ORDER = ["no_memory", "oracle_profile", "text_profile", "retrieval", "retrieval_unfiltered",
         "same_situation_history", "same_situation_no_one_offs", "full_history", "ours_all", "ours_rep", "ours_rep_grader",
         "ours_rep_grader_pre", "ours_rep_grader_hybrid"]
# (a, b, what a minus b tells us)
QUESTIONS = [
    ("oracle_profile", "no_memory", "Room for memory to help"),
    ("text_profile", "no_memory", "What a written profile adds"),
    ("same_situation_history", "no_memory", "What our teacher can pick up (needs 0.15 for M4)"),
    ("same_situation_no_one_offs", "same_situation_history", "H2: the most that filtering one-offs can gain"),
    ("retrieval", "retrieval_unfiltered", "H3: does filtering by situation help?"),
    ("ours_all", "no_memory", "What the adapter learned (needs 0.15 for M4)"),
    ("ours_all", "same_situation_history", "Adapter against its teacher"),
    ("ours_all", "text_profile", "H1: adapter against the written profile"),
    ("ours_rep_grader", "no_memory", "What the filtered adapter learned"),
    ("ours_rep_grader", "ours_all", "H2: does the one-off filter help?"),
    ("ours_rep_grader", "text_profile", "H1: filtered adapter against the written profile"),
    ("ours_rep_grader_hybrid", "ours_rep_grader_pre", "What today's conversations add (hybrid)"),
]
# What the adapter must reach on dev0 (plan section 13). Set on Dec 23, 2026, before the first training run.
MIN_GAIN, MAX_QUALITY_LOSS, MAX_COLLAPSE = 0.15, 0.30, 0.25
NEW_QUALITY = "quality_ignoring_cuts"       # see QUALITY_PROMPT in judge.py


def load(user: str = "dev0", *parts: str, cfg: Config | None = None) -> pd.DataFrame:
    """Results of one or more parts together, for example load("dev0", "baselines", "ours_all").
    Parts with other settings get them in their name: "ours_all [train_steps_30]"."""
    folder, frames = (cfg or user_config(user)).out_dir, []
    for part in parts or ("baselines",):
        df = pd.read_parquet(folder / part / "results.parquet")
        base = next(b for b in ("baselines", "ours_all", "ours_rep_grader", "ours_rep") if part.startswith(b))
        if setting := part.removeprefix(base).strip("_"):
            df["condition"] += f" [{setting}]"
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def _ordered(table: pd.DataFrame) -> pd.DataFrame:
    return table.loc[sorted(table.index, key=lambda c: (ORDER.index(c.split(" [")[0]), c))]


def _full(df: pd.DataFrame) -> pd.DataFrame:
    """Conditions that answered every question (full_history answers only a few)."""
    n = df.groupby("condition")["item_id"].nunique()
    return df[df["condition"].isin(n[n == n.max()].index)]


def scores(df: pd.DataFrame) -> pd.DataFrame:
    """Adherence on each test day, then quality and cost on the last day."""
    df = _full(df)
    table = df.pivot_table(index="condition", columns="day", values="adherence").rename(columns="day {}".format)
    last = df[df["day"] == df["day"].max()].groupby("condition")
    table["quality"] = last["quality"].mean()
    if NEW_QUALITY in df:
        table["quality, ignoring cut-offs"] = last[NEW_QUALITY].mean()
    table["memory tokens per prompt"] = last["context_tokens"].mean().round(0)
    return _ordered(table).round(2)


def comparisons(df: pd.DataFrame, setting: str = "") -> pd.DataFrame:
    """The main questions, on the last day, with 95% intervals. `setting` picks adapters that were trained
    with other settings, for example "train_steps_30"."""
    if setting:
        ours = df["condition"].str.startswith("ours")
        df = df[~ours | df["condition"].str.endswith(f"[{setting}]")]
        df = df.assign(condition=df["condition"].str.replace(f" [{setting}]", "", regex=False))
    last, rows = df[df["day"] == df["day"].max()], []
    for a, b, meaning in QUESTIONS:
        if {a, b} <= set(last["condition"]):
            diff, low, high = paired_difference(last[last["condition"].isin([a, b])], a, b)
            rows.append({"comparison": f"{a} - {b}", "difference": diff, "95% low": low, "95% high": high,
                         "meaning": meaning})
    return pd.DataFrame(rows).set_index("comparison").round(2)


def by_preference(df: pd.DataFrame) -> pd.DataFrame:
    last = _full(df)
    return _ordered(by_dimension(last[last["day"] == last["day"].max()]).T).round(2)


def by_situation(df: pd.DataFrame) -> pd.DataFrame:
    last = _full(df)
    return _ordered(last[last["day"] == last["day"].max()].pivot_table(
        index="condition", columns="situation", values="adherence")).round(2)


def mistakes(df: pd.DataFrame) -> pd.DataFrame:
    """How often one-offs were applied as habits, and how often the old value was used after the change."""
    parts = {"one-off applied": one_off_application_rate(df), "old value used": stale_rate(df)}
    table = pd.concat({k: v.unstack("day") for k, v in parts.items()}, axis=1)
    return _ordered(table.rename(columns="day {}".format, level=1)).round(2)


def ceilings(df: pd.DataFrame) -> pd.DataFrame:
    """Every condition on the few questions that full_history also answered."""
    full = df[df["condition"] == "full_history"]
    same = df[df["item_id"].isin(set(full["item_id"])) & (df["day"] == full["day"].max())]
    table = same.pivot_table(index="condition", columns="situation", values="adherence")
    table.insert(0, "all", same.groupby("condition")["adherence"].mean())
    return _ordered(table).round(2)


def tagging(df: pd.DataFrame, user: str = "dev0", part: str = "baselines", cfg: Config | None = None) -> pd.Series:
    """How often the situation tagger is right."""
    episodes = pd.read_parquet((cfg or user_config(user)).out_dir / part / "tags.parquet")
    questions = df.drop_duplicates("item_id")
    return pd.Series({"conversations": (episodes["true"] == episodes["tagged"]).mean(),
                      "test questions": (questions["situation"] == questions["query_tag"]).mean()},
                     name="tagged correctly").round(2)


# ---------------------------------------------------------------- the adapter (M4)

def over_time(df: pd.DataFrame, condition: str = "ours_all") -> pd.DataFrame:
    """One condition's score for each preference on each test day."""
    rows = df[df["condition"] == condition]
    return pd.DataFrame({f"day {d}": by_dimension(day)[condition] for d, day in rows.groupby("day")}).round(2)


def adapter_checks(df: pd.DataFrame, condition: str = "ours_all") -> pd.DataFrame:
    """Did the adapter pass M4? Quality and gain are measured on the last day."""
    last = df[(df["day"] == df["day"].max()) & df["condition"].isin([condition, "no_memory"])]
    gain, quality = (paired_difference(last, condition, "no_memory", c)[0] for c in ("adherence", "quality"))
    # The preference that changes on day 6 is supposed to drop for a while, so it doesn't count here.
    drifting = {d for dims in df.loc[df["probe_type"] == "drift", "target_dims"] for d in dims}
    days = over_time(df, condition).drop(index=list(drifting), errors="ignore")
    drop = (days.max(axis=1) - days.iloc[:, -1])
    rows = [("Beats no memory", f"+{MIN_GAIN:.2f} or more", gain, gain >= MIN_GAIN),
            ("Change in quality (1 to 5)", f"-{MAX_QUALITY_LOSS:.2f} or better", quality, quality >= -MAX_QUALITY_LOSS),
            (f"Largest drop of one preference since its best day ({drop.idxmax()})",
             f"{MAX_COLLAPSE:.2f} or less", drop.max(), drop.max() <= MAX_COLLAPSE)]
    if NEW_QUALITY in last and last[NEW_QUALITY].notna().mean() > 0.95:     # single ratings can be missing
        fair = paired_difference(last, condition, "no_memory", NEW_QUALITY)[0]
        rows.insert(2, ("The same, ignoring cut-offs (added after the first run)", f"-{MAX_QUALITY_LOSS:.2f} or better",
                        fair, fair >= -MAX_QUALITY_LOSS))
    table = pd.DataFrame(rows, columns=["check", "needed", "result", "passed"]).set_index("check")
    return table.assign(result=table["result"].map("{:+.3f}".format), passed=table["passed"].map({True: "yes", False: "NO"}))


def nights(user: str = "dev0", part: str = "ours_all", cfg: Config | None = None) -> pd.DataFrame:
    """What happened in each night's training. loss_first: before the adapter had seen the examples."""
    return pd.read_parquet((cfg or user_config(user)).out_dir / part / "consolidation_log.parquet").set_index("day").round(2)


def training_examples(user: str = "dev0", part: str = "ours_all", cfg: Config | None = None) -> pd.DataFrame:
    path = (cfg or user_config(user)).out_dir / part / "training_examples.jsonl"
    return pd.DataFrame([json.loads(x) for x in path.read_text(encoding="utf-8").split("\n") if x])


def teacher(examples: pd.DataFrame) -> pd.DataFrame:
    """Share of the teacher's answers that follow each preference, night by night. The adapter can only
    learn what the teacher shows."""
    personal = examples[examples["kind"] != "anchor"]
    follows = pd.DataFrame(personal["follows"].tolist(), index=personal["day"], dtype=float)
    return follows.groupby(level=0).mean().round(2)


def chosen_setting(user: str = "dev0", cfg: Config | None = None) -> str:
    """Are 30 training steps a night enough? Rule set on Dec 23, 2026, before the test: yes, unless the
    adapter follows more than 0.05 fewer preferences on the last day than with 100 steps."""
    df = load(user, "ours_all", "ours_all_train_steps_30", cfg=cfg)
    last = df[df["day"] == df["day"].max()].groupby("condition")["adherence"].mean()
    return "train_steps=30" if last["ours_all [train_steps_30]"] - last["ours_all"] >= -0.05 else ""


# ---------------------------------------------------------------- patterns and the one-off filter (M5)

def _patterns(cfg: Config | None, user: str):
    cfg = cfg or user_config(user)
    profile, episodes = load_user(cfg.data_dir)
    labels = json.loads((cfg.data_dir / "patterns_labels.json").read_text(encoding="utf-8"))
    return cfg, episodes, load_patterns(cfg, episodes), labels


def pattern_table(user: str = "dev0", cfg: Config | None = None) -> pd.DataFrame:
    """Every pattern after the last night. `really` comes from the answer key."""
    _, _, nights, labels = _patterns(cfg, user)
    return pd.DataFrame([{
        "pattern": p.pattern_id, "the user": p.description, "seen": p.count, "first day": p.first_day,
        "last day": p.last_day, "opposite of": ", ".join(p.opposites), "score": p.score,
        "really": labels[p.pattern_id]} for p in nights[max(nights)]]).set_index("pattern")


def grader(user: str = "dev0", cfg: Config | None = None) -> pd.Series:
    """How well the final scores tell lasting habits from one-offs. AUROC: 1 = perfect, 0.5 = guessing."""
    table = pattern_table(user, cfg)
    kept = table[table["really"].isin(["stable", "one_off"])]
    stable, chosen = kept["really"] == "stable", kept["score"] >= 0.5
    hits = (stable & chosen).sum()
    return pd.Series({"habits": stable.sum(), "one-offs": (~stable).sum(), "AUROC": auroc(kept["score"], stable),
                      "precision": hits / max(1, chosen.sum()), "recall": hits / max(1, stable.sum()),
                      "outdated (left out)": (table["really"] == "outdated").sum(),
                      "unmatched (left out)": table["really"].isin(["unmatched", "mixed"]).sum()}, name="grader").round(2)


def weights(user: str = "dev0", cfg: Config | None = None) -> pd.DataFrame:
    """How often the teacher sees each conversation, on the night it happened and on the last night."""
    cfg, episodes, nights, _ = _patterns(cfg, user)
    last, rows = max(nights), []
    first = {d: gating_weights("rep_grader", episodes, nights[d], cfg) for d in nights}
    best = gating_weights("rep_grader", episodes, nights[last], cfg, rule=max)
    for e in episodes:
        one_off = [s for s in e.signals if s.is_one_off]
        rows.append({"conversation": e.episode_id, "situation": e.situation_true,
                     "one-off": ", ".join(s.value + (" (says so)" if s.marked else "") for s in one_off),
                     "also a real preference": bool(one_off) and len(e.signals) > len(one_off),
                     "that night": first[e.day][e.episode_id], "last night": first[last][e.episode_id],
                     "last night, plan's old rule": best[e.episode_id]})
    return pd.DataFrame(rows).set_index("conversation")


def weight_summary(user: str = "dev0", cfg: Config | None = None) -> pd.DataFrame:
    """Average weights. The filter works if one-offs get much less than the rest."""
    table = weights(user, cfg)
    kind = table["one-off"].map(lambda x: "with a one-off" if x else "all others")
    columns = ["that night", "last night", "last night, plan's old rule"]
    out = table.groupby(kind)[columns].mean()
    out.insert(0, "conversations", kind.value_counts())
    return out.rename_axis("conversations ...").round(2)


def _markdown(table: pd.DataFrame) -> str:
    table = table.reset_index()
    rows = [list(table.columns)] + [["" if x == "" else f"{x:.2f}" if isinstance(x, float) else str(x) for x in r]
                                    for r in table.itertuples(index=False)]
    lines = ["| " + " | ".join(x.replace("|", "/") for x in map(str, r)) + " |" for r in rows]
    return "\n".join([lines[0], "|" + "---|" * len(rows[0])] + lines[1:])


def pattern_review(cfg: Config) -> str:
    """Everything about one user's patterns, for data/<user>/patterns_review.md."""
    table = weights(cfg=cfg)
    return "\n\n".join([
        f"# Patterns: {cfg.user_id}", "`score`: 1 = lasting habit, 0 = one-time request. `really` is from the answer key.",
        _markdown(pattern_table(cfg=cfg)), "## The grader", _markdown(grader(cfg=cfg).to_frame()),
        "## Weights", "How often the teacher sees a conversation (1 = always).", _markdown(weight_summary(cfg=cfg)),
        "## Every conversation with a one-off", _markdown(table[table["one-off"] != ""])]) + "\n"
