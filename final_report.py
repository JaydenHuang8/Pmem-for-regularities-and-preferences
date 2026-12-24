"""The final comparison across the test users (M7, plan sections 11 and 14).

    python3 final_report.py      # writes outputs/report.md, outputs/report_examples.md and outputs/figures/

What counts as support for each hypothesis was fixed on Dec 24, 2026, before any test user was run:
H1  The filtered adapter against the text profile, all questions, day 10.
    "Beats" if the whole 95% interval is above 0, "matches" if it is above -0.05.
H2  The filtered adapter against the adapter without the filter, day 10. Both parts are needed:
    a) one-offs are applied less often (the whole interval is below 0), and
    b) real preferences are kept: on standard questions, the whole interval is above -0.05.
H3  Retrieval with the situation filter against retrieval without it, day 10: the whole interval is above 0.
The average over days 4, 7 and 10 is always shown next to day 10, because the filter reacts more slowly when
a preference changes. The intervals come from resampling questions within each user. They don't cover the
differences between users: with three users, look at each one.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

import report
from config import TEST_USERS, Config, user_config
from report import NEW_QUALITY, _markdown

PARTS = ("baselines", "ours_all", "ours_rep_grader")
MARGIN = 0.05
NAMES = {
    "no_memory": "No memory", "oracle_profile": "True profile", "text_profile": "Text profile",
    "retrieval": "Retrieval", "retrieval_unfiltered": "Retrieval, any situation",
    "same_situation_history": "Same-situation history", "same_situation_no_one_offs": "Same-situation history, no one-offs",
    "full_history": "Full history", "ours_all": "Adapter, no filter", "ours_rep_grader": "Adapter with filter",
    "ours_rep_grader_pre": "Adapter with filter, before the night", "ours_rep_grader_hybrid": "Hybrid"}
KINDS = {"stable": "Stable preferences", "conditional": "Tone (depends on the situation)",
         "changed": "The preference that changed on day 6", "one_off": "After a one-off: the real preference"}


def configs(users=TEST_USERS["quick"]) -> list[Config]:
    return [user_config(u) for u in users]


def load(cfgs: list[Config] | None = None) -> pd.DataFrame:
    """Every answer of every user. `question` is unique across users."""
    df = pd.concat([report.load(c.user_id, *PARTS, cfg=c) for c in cfgs or configs()], ignore_index=True)
    return df.assign(question=df["user_id"] + "/" + df["item_id"])


# ------------------------------------------------------------------ comparing two conditions

def difference(df: pd.DataFrame, a: str, b: str, column: str = "adherence", kind: str | None = None,
               day: int | None = 10, n: int = 5000) -> dict:
    """a minus b on the same questions: first per user, then averaged over users. day=None: all test days."""
    rows = df[df["condition"].isin([a, b])]
    if day:
        rows = rows[rows["day"] == day]
    if kind:
        rows = rows[rows["probe_type"] == kind]
    if column == "follows_one_off":
        rows = rows[rows["one_off_seen"].astype(bool)]
    wide = rows.assign(value=rows[column].astype(float)).pivot_table(
        index=["user_id", "question"], columns="condition", values="value")
    diff = (wide[a] - wide[b]).dropna()
    users = [g.to_numpy() for _, g in diff.groupby(level=0)]
    rng = np.random.default_rng(0)
    draws = np.mean([rng.choice(u, (n, len(u))).mean(axis=1) for u in users], axis=0)
    return {"difference": float(np.mean([u.mean() for u in users])), "low": float(np.quantile(draws, 0.025)),
            "high": float(np.quantile(draws, 0.975)), "users": diff.groupby(level=0).mean().to_dict(), "n": len(diff)}


def verdict(rule: str, low: float, high: float) -> str:
    if rule == "above":
        return "yes" if low > 0 else "no, the opposite" if high < 0 else "unclear"
    if rule == "below":
        return "yes" if high < 0 else "no, the opposite" if low > 0 else "unclear"
    if low > 0:                                         # "not worse"
        return "yes, better"
    return "yes, within 0.05" if low > -MARGIN else "no, worse" if high < 0 else "unclear"


TESTS = [   # name, a, b, column, questions, rule
    ("H1: matches or beats the text profile", "ours_rep_grader", "text_profile", "adherence", None, "not worse"),
    ("H2a: applies fewer one-offs", "ours_rep_grader", "ours_all", "follows_one_off", "one_off", "below"),
    ("H2b: keeps the real preferences", "ours_rep_grader", "ours_all", "adherence", "standard", "not worse"),
    ("H3: filtering by situation helps", "retrieval", "retrieval_unfiltered", "adherence", None, "above"),
]


def hypotheses(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, a, b, column, kind, rule in TESTS:
        last, every = difference(df, a, b, column, kind), difference(df, a, b, column, kind, day=None)
        rows.append({"question": name, "supported on day 10?": verdict(rule, last["low"], last["high"]),
                     "day 10": _interval(last), **{u: f"{x:+.2f}" for u, x in last["users"].items()},
                     "average of all test days": _interval(every), "questions": last["n"]})
    return pd.DataFrame(rows).set_index("question")


def _interval(d: dict) -> str:
    return f"{d['difference']:+.2f} ({d['low']:+.2f} to {d['high']:+.2f})"


# ------------------------------------------------------------------ tables

def _named(table: pd.DataFrame) -> pd.DataFrame:
    return report._ordered(table).rename(index=NAMES)


def _spread(per_user: pd.DataFrame) -> pd.Series:
    """Rows: conditions, columns: users -> "mean ± standard deviation"."""
    mean, std = per_user.mean(axis=1), per_user.std(axis=1)
    return pd.Series({c: f"{mean[c]:.2f}" + (f" ± {std[c]:.2f}" if std.notna()[c] else "") for c in per_user.index})


def scores(df: pd.DataFrame) -> pd.DataFrame:
    """Mean ± standard deviation across users. full_history answered fewer questions, so it is in `ceilings`."""
    df = df[df["condition"] != "full_history"]
    per_day = df.pivot_table(index="condition", columns=["day", "user_id"], values="adherence")
    table = pd.DataFrame({f"day {d}": _spread(per_day[d]) for d in sorted(df["day"].unique())})
    last = df[df["day"] == df["day"].max()]
    for title, column in [("quality", "quality"), ("quality, ignoring cut-offs", NEW_QUALITY)]:
        table[title] = _spread(last.pivot_table(index="condition", columns="user_id", values=column))
    table["memory tokens per prompt"] = last.groupby("condition")["context_tokens"].mean().round(0).astype(int)
    return _named(table)


def by_user(df: pd.DataFrame) -> pd.DataFrame:
    """Day 10, one column per user."""
    last = df[(df["day"] == df["day"].max()) & (df["condition"] != "full_history")]
    return _named(last.pivot_table(index="condition", columns="user_id", values="adherence")).round(2)


def by_kind(df: pd.DataFrame) -> pd.DataFrame:
    """Long table: condition, user, day, kind, share of preferences followed. See KINDS."""
    out = []
    for user, rows in df[df["condition"] != "full_history"].groupby("user_id"):
        drifting = next(iter(rows.loc[rows["probe_type"] == "drift", "target_dims"]))[0]
        dims = [c.removeprefix("follows_") for c in rows if c.startswith("follows_")
                and c not in ("follows_one_off", "follows_old_value") and rows[c].notna().any()]
        standard = rows[rows["probe_type"] == "standard"]

        def followed(part: pd.DataFrame, names: list[str]) -> pd.Series:
            long = part.melt(["condition", "day"], [f"follows_{d}" for d in names]).dropna(subset="value")
            return long["value"].astype(float).groupby([long["condition"], long["day"]]).mean()
        seen = rows[(rows["probe_type"] == "one_off") & rows["one_off_seen"].astype(bool)]
        parts = {"stable": followed(standard, [d for d in dims if d not in ("tone", drifting)]),
                 "conditional": followed(standard, ["tone"]),
                 "changed": followed(rows[rows["probe_type"] != "one_off"], [drifting]),
                 "one_off": seen.groupby(["condition", "day"])["adherence"].mean()}
        out += [s.rename("followed").reset_index().assign(kind=k, user=user) for k, s in parts.items()]
    return pd.concat(out, ignore_index=True)


def kinds(df: pd.DataFrame) -> pd.DataFrame:
    """Day 10 for each kind of preference, averaged over users."""
    long = by_kind(df)
    last = long[long["day"] == long["day"].max()]
    return _named(last.pivot_table(index="condition", columns="kind", values="followed")[list(KINDS)]
                  .rename(columns=KINDS)).round(2)


def mistakes(df: pd.DataFrame) -> pd.DataFrame:
    """Averaged over users. Lower is better."""
    parts = [report.mistakes(g[g["condition"] != "full_history"]) for _, g in df.groupby("user_id")]
    return (sum(parts) / len(parts)).rename(index=NAMES).round(2)


def ceilings(df: pd.DataFrame) -> pd.DataFrame:
    """Every condition on the 20 questions per user that the full history also answered."""
    parts = {u: report.ceilings(g)["all"] for u, g in df.groupby("user_id")}
    return pd.DataFrame(parts).assign(average=lambda t: t.mean(axis=1)).rename(index=NAMES).round(2)


def limits(df: pd.DataFrame, condition: str = "ours_rep_grader") -> pd.DataFrame:
    """The checks from M4 for every test user. Two of them already failed on dev0."""
    tables = {u: report.adapter_checks(g, condition) for u, g in df.groupby("user_id")}
    first = next(iter(tables.values()))
    names = [i.split(" (")[0] if i.startswith("Largest") else i for i in first.index]
    out = pd.DataFrame({"check": names, "needed": first["needed"].tolist()})
    for u, t in tables.items():
        out[u] = [r + ("" if p == "yes" else " FAIL") for r, p in zip(t["result"], t["passed"])]
    return out.set_index("check")


def patterns(cfgs: list[Config] | None = None) -> pd.DataFrame:
    """How well habits and one-offs were told apart, and how often the teacher then saw each."""
    rows = {}
    for c in cfgs or configs():
        w = report.weight_summary(cfg=c)["last night"]
        rows[c.user_id] = pd.concat([report.grader(cfg=c), pd.Series({
            "weight of one-offs": w["with a one-off"], "weight of the rest": w["all others"]})])
    return pd.DataFrame(rows).T.rename_axis("user")


def cost(cfgs: list[Config] | None = None) -> pd.DataFrame:
    """What training one adapter costs. In use, it needs no extra tokens."""
    rows = []
    for c in cfgs or configs():
        for part in PARTS[1:]:
            log = report.nights(part=part, cfg=c)
            rows.append({"user": c.user_id, "adapter": NAMES[part], "GPU": ", ".join(sorted(log["gpu"].dropna().unique())) if "gpu" in log else "",
                         "training minutes per night": log["gpu_seconds"].mean() / 60,
                         "teacher tokens per night": round(log["teacher_tokens"].mean()),
                         "adapter numbers (millions)": log["n_parameters"].max() / 1e6})
    return pd.DataFrame(rows).set_index(["user", "adapter"]).round(1)


# ------------------------------------------------------------------ figures

INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
COLORS = {"ours_rep_grader": "#257de0", "text_profile": "#f47230", "ours_all": "#00b894",
          "oracle_profile": "#8a8a8a", "no_memory": "#c2c2c2"}       # the last two are only for orientation


def _axes(rows: int, cols: int, size: tuple[float, float], **k):
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED,
                         "xtick.color": MUTED, "ytick.color": MUTED, "axes.edgecolor": GRID})
    fig, axes = plt.subplots(rows, cols, figsize=size, facecolor="white", constrained_layout=True, **k)
    for ax in np.ravel(axes):
        ax.grid(True, axis="y", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.tick_params(length=0)
    return fig, axes


def _dot(ax, x, y, color, size=8, **k):
    ax.plot(x, y, "o", color=color, markersize=size, markeredgecolor="white", markeredgewidth=1.5, **k)


def figure_days(df: pd.DataFrame):
    """How each kind of preference is learned over the days."""
    long = by_kind(df).groupby(["kind", "condition", "day"])["followed"].mean()
    fig, axes = _axes(1, 4, (13, 3.9), sharey=True)
    for ax, (kind, title) in zip(axes, KINDS.items()):
        for c in reversed(COLORS):
            line = long[kind, c]
            ax.plot(line.index, line.values, color=COLORS[c], linewidth=2, solid_capstyle="round", label=NAMES[c])
            _dot(ax, line.index, line.values, COLORS[c], 7)
        ax.set_title(title, fontsize=10, color=INK, loc="left")
        ax.set(xticks=sorted(df["day"].unique()), xlabel="day", ylim=(-0.03, 1.05))
        ax.margins(x=0.08)
    axes[0].set_ylabel("share of preferences followed")
    handles, names = axes[0].get_legend_handles_labels()
    fig.legend(handles[::-1], names[::-1], loc="outside upper center", ncols=5, frameon=False)
    return fig


def figure_tokens(df: pd.DataFrame):
    """Preferences followed against what the memory costs in every prompt."""
    last = df[(df["day"] == df["day"].max()) & ~df["condition"].isin(["full_history", "ours_rep_grader_pre"])]
    points = last.groupby("condition").agg(x=("context_tokens", "mean"), y=("adherence", "mean"))
    fig, ax = _axes(1, 1, (8.6, 5))
    ax.set_xscale("symlog", linthresh=100, linscale=0.6)
    ax.set_xlim(-14, 14000)
    ax.set_ylim(points["y"].min() - 0.04, points["y"].max() + 0.04)
    for c, p in points.iterrows():
        ours = c in ("ours_rep_grader", "ours_all")
        _dot(ax, p.x, p.y, COLORS["ours_rep_grader"] if ours else "#8a8a8a", 11 if ours else 9)
    fig.canvas.draw()       # fixes the scale, so that the label positions below are right
    taken: list[tuple[float, float]] = []
    for c, p in points.sort_values("y", ascending=False).iterrows():
        x, y0 = ax.transData.transform((p.x, p.y))
        left, y = p.x > 2000, y0            # labels at the right edge go to the left of their point
        while any(abs(y - t[1]) < 14 and abs(x - t[0]) < 190 for t in taken):       # keep labels apart
            y -= 2
        taken.append((x, y))
        ax.annotate(NAMES[c], (p.x, p.y), xytext=(-9 if left else 9, (y - y0) * 72 / fig.dpi),
                    textcoords="offset points", va="center", ha="right" if left else "left", fontsize=9, color=INK,
                    fontweight="bold" if c in ("ours_rep_grader", "ours_all") else "normal")
    ax.set(xlabel="memory tokens added to every prompt (log scale)", ylabel="share of preferences followed, day 10")
    ax.set_xticks([0, 100, 1000, 10000], ["0", "100", "1,000", "10,000"])
    ax.minorticks_off()
    return fig


def figure_hypotheses(df: pd.DataFrame):
    """The planned comparisons on day 10: average with 95% interval, and each user as a small dot."""
    fig, axes = _axes(1, 1, (9, 3.4))
    names = []
    for i, (name, a, b, column, kind, _) in enumerate(TESTS):
        d, y = difference(df, a, b, column, kind), len(TESTS) - 1 - i
        axes.plot([d["low"], d["high"]], [y, y], color=COLORS["ours_rep_grader"], linewidth=2, solid_capstyle="round")
        for x in d["users"].values():
            _dot(axes, x, y - 0.24, "#8a8a8a", 6)
        _dot(axes, d["difference"], y, COLORS["ours_rep_grader"], 11)
        axes.annotate(f"{d['difference']:+.2f}", (d["difference"], y), xytext=(0, 9), textcoords="offset points",
                      ha="center", fontsize=9, color=INK)
        names.append(name + ("\n(further left is better)" if column == "follows_one_off" else ""))
    axes.axvline(0, color=MUTED, linewidth=1)
    axes.set_yticks(range(len(TESTS))[::-1], names, color=INK)
    axes.set(ylim=(-0.6, len(TESTS) - 0.4), xlabel="difference on day 10 (large dot: average, line: 95% interval, small dots: users)")
    axes.grid(False, axis="y")
    axes.grid(True, axis="x", color=GRID, linewidth=0.8)
    return fig


def figure_grader(cfgs: list[Config] | None = None):
    """The grader's final score for every pattern."""
    cfgs = cfgs or configs()
    fig, axes = _axes(1, len(cfgs), (3.2 * len(cfgs) + 0.6, 3.4), sharey=True, squeeze=False)
    kinds_ = {"stable": "lasting\nhabit", "outdated": "outdated", "one_off": "one-off"}
    for ax, c in zip(axes[0], cfgs):
        table = report.pattern_table(cfg=c)
        for x, kind in enumerate(kinds_):
            values = np.sort(table.loc[table["really"] == kind, "score"].to_numpy(dtype=float))
            shift = (np.arange(len(values)) - (len(values) - 1) / 2) * 0.09
            _dot(ax, x + shift, values, COLORS["ours_rep_grader"], 9)
        ax.set_title(c.user_id, fontsize=10, color=INK, loc="left")
        ax.set_xticks(range(3), kinds_.values(), color=INK)
        ax.set(xlim=(-0.5, 2.5), ylim=(-0.04, 1.04))
    axes[0][0].set_ylabel("grader's score")
    return fig


# ------------------------------------------------------------------ the report

def examples(df: pd.DataFrame, limit: int = 1200) -> str:
    """One question per situation, answered on day 10 for the first test user. Chosen by position, not by result."""
    out = ["# Example answers", f"The first standard question of each situation, for {df['user_id'].iloc[0]} on day 10. "
           f"Answers are shortened to {limit:,} characters."]
    rows = df[(df["user_id"] == df["user_id"].iloc[0]) & (df["day"] == df["day"].max())]
    for item in [f"std_{s}_0" for s in rows["situation"].unique()]:
        part = rows[rows["item_id"] == item].set_index("condition")
        first = part.iloc[0]
        out.append(f"## {first['situation']}\n\n**Request:** {first['prompt']}")
        for c in [c for c in report.ORDER if c in part.index]:
            r = part.loc[c]
            missed = [d for d in r["target_dims"] if not r[f"follows_{d}"]]
            text = r["response"][:limit] + (" ..." if len(r["response"]) > limit else "")
            out.append(f"### {NAMES[c]}\n\nMissed: {', '.join(missed) or 'nothing'}\n\n````text\n{text}\n````")
    return "\n\n".join(out) + "\n"


def conclusions(path: Path) -> list[str]:
    """The conclusions were written by hand after reading the results. They are taken over from the existing
    report, so that running this script again never loses them."""
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    found = re.search(r"^## Conclusions\n.*?(?=^## The three hypotheses\n)", old, re.S | re.M)
    return [found[0].strip()] if found else []


def write(cfgs: list[Config] | None = None) -> Path:
    import matplotlib
    matplotlib.use("Agg")
    cfgs = cfgs or configs()
    df, root = load(cfgs), Path(cfgs[0].output_root)
    (root / "figures").mkdir(parents=True, exist_ok=True)
    for name, fig in {"days": figure_days(df), "tokens": figure_tokens(df), "hypotheses": figure_hypotheses(df),
                      "grader": figure_grader(cfgs)}.items():
        fig.savefig(root / "figures" / f"{name}.png", dpi=160, facecolor="white")
    rules = __doc__.split("was run:\n", 1)[1].strip()
    sections = [
        f"# Results: {len(cfgs)} test users",
        "Made by `final_report.py`. The settings were tuned on `dev0` only and frozen before these users ran.",
        *conclusions(root / "report.md"),
        "## The three hypotheses", _markdown(hypotheses(df)), "![](figures/hypotheses.png)",
        "**The rules, fixed beforehand:**\n\n```text\n" + rules + "\n```",
        "## Scores", "Share of preferences followed, mean ± standard deviation across users. Quality is from day 10.",
        _markdown(scores(df)), "Day 10 for each user:", _markdown(by_user(df)), "![](figures/tokens.png)",
        "## Kinds of preferences", "Day 10, averaged over users.", _markdown(kinds(df)), "![](figures/days.png)",
        "## Mistakes", "Lower is better. For preferences with two values, the old value can also be the model's habit, so "
        "compare with no memory.", _markdown(mistakes(df).set_axis([" ".join(c) for c in mistakes(df).columns], axis=1)),
        "## The full history", "On the 20 questions per user that it answered.", _markdown(ceilings(df)),
        "## Patterns and the grader", _markdown(patterns(cfgs)), "![](figures/grader.png)",
        "## Known limits", "The checks from M4 for the adapter with the filter. The settings were frozen although two of them "
        "failed on `dev0` (quality and the largest drop).", _markdown(limits(df)),
        "## Cost of training", _markdown(cost(cfgs))]
    (root / "report.md").write_text("\n\n".join(sections) + "\n", encoding="utf-8")
    (root / "report_examples.md").write_text(examples(df), encoding="utf-8")
    return root / "report.md"


if __name__ == "__main__":
    print("Saved", write())
