# Pmem-for-regularities-and-preferences

Tests whether a small LoRA adapter can learn one user's implicit and conditional preferences
through nightly context distillation, compared with retrieval and a written profile.

New here? Start with `WALKTHROUGH.md`.

## Setup

Paste your Claude API key into `.env` after `ANTHROPIC_API_KEY=`. Then, in WSL (Ubuntu), from
this folder:

```
bash setup.sh                                 # once: installs packages, checks GPU and API key
source ~/venvs/pmem/bin/activate.fish         # in every new fish terminal
```

`.env` is ignored by git. If it's missing, copy `.env.example`.

**GPU steps (from M2 on) run in Google Colab.** Push your changes, then open
[colab.ipynb in Colab](https://colab.research.google.com/github/JaydenHuang8/Pmem-for-regularities-and-preferences/blob/main/colab.ipynb)
and follow the notes at the top.
[benchmark.ipynb](https://colab.research.google.com/github/JaydenHuang8/Pmem-for-regularities-and-preferences/blob/main/benchmark.ipynb)
times each GPU type and estimates how long the whole experiment would take.

## Run

```
python3 run.py --dry-run                  # tiny end-to-end run with fake models: free, no GPU
python3 data_gen.py --user dev0 --stub    # preview the synthetic user with placeholder text
python3 data_gen.py --user dev0           # generate the real one (needs the API key)
python3 eval_gen.py --user dev0           # write the test questions (needs the API key)
python3 run.py --user dev0 --part baselines   # the baselines (run in Colab)
python3 -m pytest                         # tests
```

Synthetic users are saved in `data/<user>/` and tracked by git, so Colab gets the same ones.
Results go to `outputs/<run name>/results.parquet`, or to Google Drive when run in Colab.

## Status

M0 (scaffolding), M1 (synthetic users), M2 (test questions and judge) and M3 (baselines on `dev0`) have been run.
M2 missed one bar by 0.002, which Jayden accepted (`outputs/progress_M2.md`). M4, training the adapter, has had its
first run: it beats no memory, but two checks fail (`outputs/progress_M4.md`). The one-off filter (M5) is ready to run. `WALKTHROUGH.md` explains every step so far.
