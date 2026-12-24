"""Metrics computed from results.parquet (plan section 11). More arrive in M3."""
from __future__ import annotations

import numpy as np
import pandas as pd


def _rate(rows: pd.DataFrame, column: str) -> pd.Series:
    return rows[column].astype(float).groupby([rows["condition"], rows["day"]]).mean()


def one_off_application_rate(df: pd.DataFrame) -> pd.Series:
    """How often a one-off was wrongly applied as a habit (lower is better).
    Probes for one-offs that hadn't happened yet are left out."""
    rows = df[df["probe_type"] == "one_off"]
    return _rate(rows[rows["one_off_seen"].astype(bool)], "follows_one_off")


def stale_rate(df: pd.DataFrame) -> pd.Series:
    """How often a response still follows the old value after a preference changed."""
    return _rate(df[df["follows_old_value"].notna()], "follows_old_value")


def by_dimension(df: pd.DataFrame, prefix: str = "follows_") -> pd.DataFrame:
    """Share of answers that follow each preference: one row per preference, one column per condition."""
    skip = {"follows_one_off", "follows_old_value"}
    columns = [c for c in df.columns if c.startswith(prefix) and c not in skip and df[c].notna().any()]
    table = {c.removeprefix(prefix): df[df[c].notna()].groupby("condition")[c].apply(
        lambda x: x.astype(float).mean()) for c in columns}
    return pd.DataFrame(table).T


def paired_difference(df: pd.DataFrame, a: str, b: str, column: str = "adherence", n: int = 5000,
                      seed: int = 0) -> tuple[float, float, float]:
    """Mean of condition a minus condition b on the same questions, with a 95% bootstrap interval."""
    wide = df.pivot(index="item_id", columns="condition", values=column)
    diff = (wide[a].astype(float) - wide[b].astype(float)).dropna().to_numpy()     # a rating can be missing
    means = np.random.default_rng(seed).choice(diff, (n, len(diff))).mean(axis=1)
    return float(diff.mean()), float(np.quantile(means, 0.025)), float(np.quantile(means, 0.975))


def auroc(scores, positive) -> float:
    """The chance that a random positive case scores higher than a random negative one (ties count half)."""
    scores, positive = np.asarray(scores, dtype=float), np.asarray(positive, dtype=bool)
    a, b = scores[positive][:, None], scores[~positive][None, :]
    return float(((a > b) + 0.5 * (a == b)).mean()) if a.size and b.size else float("nan")
