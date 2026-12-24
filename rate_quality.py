"""Adds the quality rating that ignores cut-off endings to results made before it existed.

    python3 rate_quality.py --user dev0        # needs the API key, no GPU

The old rating stays. Every condition gets the same new one, and Claude never sees which condition it rates.
"""
from __future__ import annotations

import argparse
import os
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from config import USER_SEEDS, Config, user_config
from judge import rate_quality
from llm_clients import make_generator
from report import NEW_QUALITY


def add_ratings(cfg: Config, workers: int = 8) -> None:
    helper = make_generator(cfg)[1]
    for path in sorted(cfg.out_dir.glob("*/results.parquet")):
        df = pd.read_parquet(path)
        if path.parent.name in ("judge_check", "model_check") or NEW_QUALITY in df:
            continue
        with ThreadPoolExecutor(workers) as pool:
            df[NEW_QUALITY] = list(pool.map(lambda r: rate_quality(r[0], r[1], helper), zip(df["prompt"], df["response"])))
        df[NEW_QUALITY] = df[NEW_QUALITY].astype(float)
        tmp = path.with_suffix(".tmp")      # write, then rename: a stopped run can't damage the results
        df.to_parquet(tmp)
        os.replace(tmp, path)
        missing = df[NEW_QUALITY].isna().sum()
        print(f"{path.parent.name}: rated {len(df) - missing} of {len(df)} answers, ${helper.cost:.2f} so far", flush=True)
    print("Done")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Rate quality again, ignoring cut-off endings.")
    parser.add_argument("--user", choices=list(USER_SEEDS), default="dev0")
    add_ratings(user_config(parser.parse_args().user))
