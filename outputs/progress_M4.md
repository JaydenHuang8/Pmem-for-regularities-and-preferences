# M4: Training the adapter (first run Dec 23, 2026)

**Status:** first run on `dev0` finished. **1 of 3 acceptance checks passes, so M4 is not accepted yet.** One user, one
run, default settings, no tuning.

| check, day 10 | needed | result |
|---|---|---|
| ours_all - no_memory | >= 0.15 | **+0.23 (0.12 to 0.35): pass** |
| quality against no_memory | >= -0.30 | **-0.50 (-0.70 to -0.30): FAIL** |
| largest drop of a preference since its best day | <= 0.25 | **0.50, structure: FAIL** |

| ours_all minus | day 4 | day 7 | day 10 |
|---|---|---|---|
| text_profile | +0.24 (0.16 to 0.33) | +0.06 (-0.04 to 0.17) | +0.07 (-0.02 to 0.17) |
| same_situation_history (teacher) | -0.02 (-0.08 to 0.05) | +0.05 (-0.02 to 0.13) | +0.08 (0.01 to 0.16) |

**Why structure collapsed (0.85, 0.40, 0.35)**
- Only in coding: 0.83, 0.17, 0.00. In learning it stays at 0.88, 0.75, 0.88.
- It follows the teacher. The teacher's coding answers put the example first in 1.00 (night 4), 0.22 (night 7), 0.00
  (night 8), 0.33 (night 9) and 0.00 (night 10) of cases. The one-offs d07e1 and d10e0 both ask to explain first.
- Work emails: 4 of 12 casual on day 10, 0 before. The teacher's emails were formal in 0.18 of cases on night 10, 1.00
  on all other nights. The cause is d10e3.
- **d07e1 and d10e3 are exactly the two conversations that `w_i = max` would let through** (see progress_M3). This is
  now stronger evidence for `min`.
- Limit to expect: even without any one-offs, the teacher's day-7 coding structure is only 0.25, and 0.50 on day 10.

**Why quality dropped** (Dec 24: too strong. Ignoring cut-offs, the drop is still 0.42. See progress_M5.)
- Coding: -1.14. All other situations together: -0.18 (-0.34 to -0.05).
- All 22 coding answers are cut off at 600 tokens (6 of 22 with no memory). Questions where only the adapter's
  answer is cut: -1.12 (n = 16). Neither cut: -0.29 (n = 28). Cut-offs are estimated from how the text ends.
- The true profile also loses 0.50, so the measure punishes any system that learns "detailed".

**Overtraining**
- loss_last is 0.01 to 0.02 every night: the 80 answers are memorized (100 steps x 8 = 10 passes).
- loss_first rises from 0.56 (night 1) to 0.92 (night 10). It should fall. Try fewer steps on `dev0`.
- No sign of copying: 20-word sequences from training appear in 3% of the adapter's answers.

**Drift:** JavaScript in 9 of 16 answers on day 7 (teacher 2, text profile 15) and 13 of 16 on day 10 (11, 15).

**Odd:** nights 1 to 4 took about 600 s of training each, nights 5 to 10 about 110 s. That fits a session that started
on a smaller GPU and continued on another after day 4. The log doesn't record the GPU yet. It should.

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
