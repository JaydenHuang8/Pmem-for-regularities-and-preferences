"""Result tables for one user. Every function returns a DataFrame, for display in the notebook."""
from __future__ import annotations

import json

import pandas as pd

from config import Config, user_config
from metrics import by_dimension, one_off_application_rate, paired_difference, stale_rate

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
]
# What the adapter must reach on dev0 (plan section 13). Set on Dec 23, 2026, before the first training run.
MIN_GAIN, MAX_QUALITY_LOSS, MAX_COLLAPSE = 0.15, 0.30, 0.25


def load(user: str = "dev0", *parts: str, cfg: Config | None = None) -> pd.DataFrame:
    """Results of one or more parts together, for example load("dev0", "baselines", "ours_all")."""
    folder = (cfg or user_config(user)).out_dir
    return pd.concat([pd.read_parquet(folder / p / "results.parquet") for p in parts or ("baselines",)],
                     ignore_index=True)


def _ordered(table: pd.DataFrame) -> pd.DataFrame:
    return table.loc[[c for c in ORDER if c in table.index]]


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
    table["memory tokens per prompt"] = last["context_tokens"].mean().round(0)
    return _ordered(table).round(2)


def comparisons(df: pd.DataFrame) -> pd.DataFrame:
    """The questions the baselines answer, on the last day, with 95% intervals."""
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
