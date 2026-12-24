# M4: Training the adapter (code ready Dec 23, 2026)

**Status:** code finished and tested on a tiny random Qwen3 (CPU). Not yet run on Qwen3-4B.

**Done**
- `consolidation.py`: picks each night's requests (`pick_requests`), asks the teacher (`ask_teacher`), trains
  (`consolidate`). Gating is one function, `gating_weights`, so M5 only has to add modes there.
- `llm_clients.py`: `HFBaseModel` trains, saves, loads and uses LoRA adapters. The teacher's sampled answers are
  cached, with a note on whether each one finished.
- `run.py --part ours_all`: 10 nights, tests on days 4, 7 and 10. Adapters and results are saved on every test day, so
  a stopped session continues there. They are only reused with exactly the same settings, data and
  `TRAINING_VERSION`. `--set train_steps=50` tries other settings in their own folder, on `dev0` only (R5).
- `report.py`: `adapter_checks`, `over_time`, `nights`, `teacher`.
- 112 tests pass.

**Checked with real training on the tiny model**
- Loss falls and the adapter reproduces its targets. Base weights, base answers and teacher answers don't change.
- Two adapters don't affect each other. Saving, loading and continuing equals never stopping.
- A run stopped on night 9 and restarted gives the same 198 answers as an uninterrupted one.
- bf16 with float32 adapters, gradient checkpointing (small GPUs), and running out of memory in the middle of a step.

**Deviations from the plan**
1. Teacher answers: up to 600 tokens instead of 300. In M3, code had started within about 300 tokens in only 62% of
   the same-situation coding answers, and within about 600 in 95%. This makes teacher time longer.
2. The teacher only sees episodes with the same predicted situation. The plan's extra 30% for patterns tagged "all"
   can't exist before M5, and mixed history barely helped (full_history +0.04 and +0.03).
3. Sampling uses temperature 0.7 as planned, plus top_p 0.8 and top_k 20, which Qwen recommends.
4. If a day has too few unused requests, replay fills the gap. This doesn't happen with the four quick-run users.
5. Section 13 gives no number for "no dimension collapses". Set before the first run: no preference may end more than
   0.25 below its best test day. The drifting preference is left out.
6. The optimizer starts fresh every night. Only the adapter carries over.

**Analysis only:** the judge also scores the teacher's training answers against the true profile, night by night.
Training never sees this. It tells us whether a bad result comes from the teacher or from the training.

**How to read the first run**
- Adapter close to `same_situation_history`: training works. Improve the teacher next (gating in M5, then recency).
- Adapter far below it: raise steps or the learning rate, on `dev0` only.
- Quality more than 0.3 down: raise the anchor share to 30% (section 15). The teacher itself loses 0.39.
- Still using Rust after day 6 while the teacher uses JavaScript: replay is holding on to old answers.
