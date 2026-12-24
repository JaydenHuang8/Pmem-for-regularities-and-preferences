# Technical notes

What was built in each milestone, the key numbers, and every deviation from the plan. For the results, read `report.md`.
For an explanation in plain language, read `WALKTHROUGH.md` in the main folder.

M0 scaffolding · M1 synthetic users · M2 test questions and judge · M3 baselines · M4 adapter · M5 and M6 filter and
hybrid · M7 final runs

---

## M0: Scaffolding (Dec 22, 2026)

**Done:** config, schemas, cached Claude wrapper, Qwen wrapper, stubs, episode store with
situation filter, 6 of 11 conditions, judge format and parsing, results writer.

**Check:** the dry run (1 day, 2 episodes, 3 eval items, 6 conditions) writes 18 rows, and
13 tests pass. All of it used stub models, so the scores mean nothing.

**Deviations from the plan**
- Added `check_setup.py` and `tests/`.
- Temperature is never sent to Claude: Haiku 5.5 and Sonnet 5.6 don't accept it. Reruns are
  reproducible through the cache instead.
- Added result columns: `one_off_seen` (had the one-off happened by this checkpoint?),
  `n_episodes_dropped`, `adapter`, `is_stub`.

**Questions raised, all approved by Jayden on Dec 22, 2026 and now implemented**
1. The hybrid and its adapter-only comparison are evaluated before the night's consolidation.
2. Probes for one-offs that haven't happened yet are left out of the one-off rate.
3. The judge records `follows_old_value` on drift probes.

---

## M1: Synthetic user generator (Dec 22, 2026)

**Status: accepted.** `dev0` has 60 conversations (third run, $0.44). Every quality check passes, the agent
read all 60, and Jayden approved the samples on Dec 22, 2026. `dev0` is frozen: don't regenerate it.

**Done**
- `data_gen.py`: profile, schedule, requests, conversations, quality report, review file.
- The three approved plan changes (hybrid timing, one-off scoring, old-value field), with tests.

**First real run: what was wrong and what changed** (found by reading all 60 conversations)
- 15 follow-ups copied our instructions ("100 to 140 words", "a few extra tips"), and 1 reply said
  "Example first:". The person's wants now have their own plain wording (`catalog.WANTS`), and copied
  phrases are rejected.
- All 3 unclear cues came from "pastes own rewrite" used for length. That pairing is gone.
- In 3 of the 4 marked one-offs, "just this once" also covered a real preference. Marked one-offs now
  carry no second cue.
- Some follow-ups gave a task-specific reason, which makes a stable preference look like a one-time
  need. The prompt now forbids reasons. Not checked automatically, so look for it in review.

**Second real run: stopped at `d06e2`** ("meant to be concise but has 196 words")
- Likely cause: Claude wrote a second `<reply>`, and a greedy match merged them. Not confirmed, because
  rejected replies weren't saved. Now only the first tag counts, and rejected replies go to
  `outputs/cache/rejected.jsonl`.
- Retries now tell Claude why the last attempt failed. One failure no longer stops the other 59.
- 43 saved conversations from this run were clean, so the new wording works.
- The schedule allowed the same one-off up to 6 times per user, which is a habit, not a one-off. Now at
  most 2 (`max_same_one_off`). Side effect: with k = 3, `rep` gating alone never gives a one-off full
  weight. Keep that in mind when comparing `rep` with `rep_grader`.

**Third real run: accepted by the agent.** 7 conversations needed a rewrite. Minor points, left as they are:
- Some wording repeats. "Stiff" describes replies that are too formal in 8 conversations.
- 2 follow-ups still hint at a reason ("too chummy for a director", "too chatty and thin for IT"). Both
  are about work emails, where they fit the preference anyway.

These are prompt and schedule details. Hypotheses, conditions and profiles are unchanged. The agent's
shell can't reach the Claude API, so everything that calls Claude runs in Jayden's terminal.

**Details the plan left open**
- One-offs never fall on the drifting dimension, where they would look like the drift.
- The drifting dimension gets at least 3 cues before and 3 after the change.
- Tone gets at least 4 cues in each of its three situations.
- Apart from planned cues, the first reply matches the user's other preferences.
- Added a blind check: Haiku reads each cue without the answer key and must match it.
- Conversations stay under 1,500 characters up to the cue, to fit the 400-token cut
  (confirmed in M2: the longest is 349 tokens).

**Approved by Jayden on Dec 22, 2026 and implemented**
- A preference never changes to the model's likely default (detailed, Python, explanation first,
  bullets). This changed `dev0` (now Rust to JavaScript), `test1` and `test3` (reversed). For
  two-value preferences the old value is then the default, so read the stale rate against `no_memory`.
- GPU work moves to Colab (T4), because the local GPU is an RTX 3050 Laptop with 4 GB.

**Colab setup**
- `colab.ipynb`: code from GitHub, key from Colab Secrets, results and cache on Google Drive through
  `PMEM_OUTPUT_ROOT`.
- Synthetic users moved from `outputs/<user>/` to `data/<user>/`, which git tracks.
- The Qwen wrapper was tested on CPU with a tiny random Qwen2 model. That exposed the
  `repetition_penalty` in Qwen's default settings, which made "greedy" answers not greedy. Now 1.0.

**Test users (generated Dec 23, 2026, $1.72 for conversations and questions). Frozen: don't regenerate.**
- `test2` passes every check. `test1` has 3 flagged conversations (d01e1, d02e5, d10e0) and `test3` has 1
  (d10e4). In all four, the planned cue is clear and the checker read one extra cue. In d10e0 and d10e4 the
  extra cue matches the user's real preference anyway. Accepted as they are.
- The agent read the follow-up message in all 180 conversations: no stated rules, no copied instructions.
- `test3` changes to `example_first` on day 6. In coding, Qwen often shows code first by default, so half of
  its drift probes may look right without any memory. Read them against `no_memory`.
- Nothing may be tuned on these users. Only data quality was checked, not scores.

---

## M2: Test questions and judge (started Dec 22, 2026)

**Status:** finished, with one bar missed by 0.002. `dev0`'s test questions are written ($0.11), read and frozen.
Jayden accepted this result on Dec 23, 2026. The bar itself was not changed.

**Final judge check (Dec 23, Qwen3-4B-Instruct-2507, 600 tokens, 66 questions)**

| check | needed | result |
|---|---|---|
| oracle_profile - no_memory | >= 0.300 | **0.298 (0.19 to 0.41): MISS** |
| wrong_profile - no_memory | <= 0 | -0.39 (-0.48 to -0.29): pass |
| agreement with Jayden | >= 80% of 30 | 27 of 30, 90% (about 74% to 97%): pass |

- Earlier runs of the first check gave +0.36 and +0.32 at 400 tokens. The bar was not changed.
- Gain by situation: coding +0.64, learning +0.58, planning +0.30, casual_chat 0.00 (already at 1.00 without
  memory), work_email -0.17 (the model mixes the casual rule into emails).
- Disagreements: L10 format (half list, half prose), L13 code_language (cut off before any code, so "neither" is
  right by the rules), L15 tone (between formal and neutral). The labels stay as they are.

**Done**
- `eval_gen.py`: 66 test questions per user (40 standard, 18 one-off, 8 drift) and 100 training prompts.
  Test topics and training topics are separate lists. Overlap is checked by shared words here (limit 0.3;
  unrelated real questions reach at most 0.19) and by bge-small in Colab (limit 0.9, R6).
- `judge.py`: blind judge plus rule-based checks. `validate_judge.py`: acceptance checks, report, label page.
- Qwen now answers in batches, splits a batch that doesn't fit in memory, and saves finished answers, so a
  stopped Colab run can continue. On a tiny stand-in model, batched answers equal one-by-one answers.
- The cache no longer pays twice for identical requests made at the same moment.

**Fixed in `dev0`'s questions before first use** (found by reading all 66 questions and 100 training prompts)
- One training prompt nearly repeated `drift_6` (0.35 shared words, under the old limit of 0.5). Replaced,
  and `eval_gen.py` now skips such prompts automatically.
- `drift_1` and `drift_7` mentioned a web form and an account page, which hints at JavaScript. Edited by
  hand. New coding questions may not say where the code runs. `std_coding_7` still mentions a blog.

**First judge check, Qwen2.5-1.5B-Instruct, `dev0`, day 10** (198 answers, $0.03, T4: 25 tokens/s for a single
answer, peak 3.2 GB)

| | no_memory | oracle_profile | wrong_profile |
|---|---|---|---|
| adherence | 0.42 | 0.64 | 0.33 |
| quality | 3.15 | 3.15 | 2.97 |

- Oracle minus no memory: +0.22, needed +0.30. **Fail.** Wrong profile minus no memory: -0.09. Pass.
- Cause: the model ignores most of the profile (tone, format and structure). It follows language and length.
  This run used the version of `drift_1` and `drift_7` from before the fix.
- All conversations together are 18,613 Qwen tokens, and every cue is within the 400-token cut (longest 349).
- Closest test/training pair by meaning: 0.89, just under the limit of 0.90. The script now prints the pairs.

**Fixed after this run**
- The judge gets the word count for the length question. Before, it called 17 answers of 75 or more words
  concise.
- Code blocks that are cut off count as code.

**Model comparison** (`compare_models.py`). Rule fixed beforehand: the smallest model where the true profile
adds at least 0.30 and the full history adds at least 0.15 over no memory. The second part is there because
the same model is the teacher in M4. Also tests a short reminder after the request.

**Model comparison, first run (Dec 23, `dev0`, day 10)**

| gain over no_memory | needed | Qwen2.5-1.5B | Qwen3-4B-2507 |
|---|---|---|---|
| oracle_profile (66 questions) | +0.30 | +0.16 (0.06 to 0.26) | **+0.36 (0.24 to 0.46)** |
| oracle_profile_reminder (66) | +0.30 | +0.19 | +0.33 |
| full_history (20) | +0.15 | +0.10 (-0.01 to 0.21) | +0.12 (-0.03 to 0.28) |
| full_history_reminder (20) | +0.15 | +0.08 | +0.10 |

- By the rule fixed beforehand, **neither model passes both tests**.
- Qwen3-4B with the full history: +0.25 outside work emails, -0.38 in work emails. (First read as leakage from
  other situations. **Withdrawn**, see the second run.)
- The reminder doesn't help, and makes emails more casual (8 of 12, against 2 of 12). Don't use it.
- **Changed after seeing this:** added `same_situation_history` (up to 6,000 tokens, 66 questions, same 0.15
  bar), because the teacher in section 9.4 mostly sees same-situation episodes. It uses true situations.
- Quality for Qwen3-4B: 4.03 with no memory, 3.47 with the true profile. About 9 in 10 of the profile answers
  hit the 400-token limit and stop mid-answer, against 6 in 10 with no memory. Consider about 700 tokens.
- Time on the T4 for Qwen3-4B: 198 short prompts in 4.7 min, 40 full-history prompts in 42 min. Peak 12.5 GB.
  At that speed, `full_history` for one user in M3 (5 checkpoints x 66) would take almost 6 hours, and the
  M4 teacher many more. That is why the scale was reduced (below).

**Model comparison, second run (Dec 23, `dev0`, day 10). Decision: Qwen3-4B-Instruct-2507**

| gain over no_memory | needed | Qwen2.5-1.5B | Qwen3-4B-2507 |
|---|---|---|---|
| oracle_profile (66) | +0.30 | +0.18 | **+0.32 (0.20 to 0.43)** |
| same_situation_history (66) | +0.15 | +0.06 | **+0.21 (0.08 to 0.33)** |
| full_history (20) | (+0.15) | +0.02 | +0.04 (-0.11 to 0.19) |

- This run used a bigger GPU (peak 20.4 GB) and bf16, so all answers were new. The same condition moved by up to
  about 0.06 between the runs (full_history, 20 questions). Treat smaller differences as noise.
- **The teacher follows the most recent one-off.** The last email (d10e3) and the last coding conversation (d10e0)
  are one-offs. Casual emails: 5 of 12, against 0 with no memory. Explaining first in code: 10 of 12, against 6.
  It isn't universal: the last casual chat is a one-off for short answers, and nothing changed there.
- So the drop in emails can't be blamed on other situations alone.
- Added `same_situation_no_one_offs` (uses the answer key): the upper limit for H2.
- Quality: 4.12 with no memory, 3.68 with history, 3.39 with the profile, still at 400 tokens.

**A flaw in the plan, fixed in M4.** Section 9.4 samples episodes by weight until 6,000 tokens are full.
All conversations of one situation are only about 3,600 to 4,700 tokens, so every one would always be included
and the gating weights would do nothing. Instead, include each episode with probability equal to its weight.

**Speed test** (`benchmark.py`, A100 40 GB, Colab Pro, Dec 23). Short answer 0.4 s, same-situation 2.5 s, full
history 11.0 s, LoRA step 0.8 s, peak 38.8 GB. The peak is close to the limit: use a smaller micro-batch or
checkpointing in M4. Bigger GPUs now get bigger batches, and GPUs with bf16 use it. Saved answers from bf16 and
fp16 are kept apart.

**Scale, decided by Jayden on Dec 23:** a quick run now with 3 test users, a full run later. See `SCALES` in
`config.py`. Quick: days 4, 7, 10; adapters `all` and `rep_grader`; 80 examples and 100 steps a night (30 since Dec 24, see M5);
`full_history` on day 10 with 20 questions. `same_situation_history` became a regular condition (the teacher's
ceiling). Answers may now be 600 tokens long, because about two thirds were cut off at 400.

**Deviations from the plan**
- *Blind judge.* The plan gave the judge the true value and asked "follows: yes/no". Now it picks the value
  that fits the answer, and code compares. This removes a bias towards "yes", answers the one-off and
  old-value questions in the same call, and lets one judgement be reused on every day.
- *Verbosity rule.* A fixed cut at 75 words replaces the per-situation median, which would call half of all
  answers "concise" even if every one were long.
- *Labels.* An offline web page replaces filling in `judge_check.csv`, because the answers are long.
- *Profile template.* The oracle profile is written in plain sentences instead of labels like
  "structure: example_first", which a 1.5B model may not understand.

**Definitions that matter**
- In coding answers, showing the code before explaining counts as `example_first`, as in the M1 conversations.
  Qwen may do this by default, so check `no_memory` for structure in coding.
- `tone`, `format`, `structure` and `code_language` allow "neither", which never counts as following.

---

## M3: Baselines (finished Dec 23, 2026)

**Status:** all 1,406 answers graded on `dev0`. One user, one run: the intervals cover questions, not users.

**Done**
- `run.py --user <id> --part baselines`: goes through all 10 days, tests on days 4, 7 and 10.
- `text_profile.py`: Claude Sonnet updates a profile of at most 150 words every night.
- `report.py`: tables for scores, preferences, situations, mistakes, ceilings and tagging accuracy.
- Tests check that no condition uses conversations from the future.

**Adherence**

| condition | day 4 | day 7 | day 10 | quality (day 10) | memory tokens |
|---|---|---|---|---|---|
| no_memory | 0.58 | 0.58 | 0.58 | 4.26 | 0 |
| text_profile | 0.68 | 0.74 | 0.73 | 3.88 | 244 |
| retrieval | 0.90 | 0.67 | 0.73 | 3.92 | 911 |
| retrieval_unfiltered | 0.83 | 0.66 | 0.72 | 3.97 | 901 |
| same_situation_history | 0.94 | 0.75 | 0.73 | 3.86 | 4,054 |
| same_situation_no_one_offs | 0.92 | 0.77 | 0.85 | 3.86 | 3,191 |
| oracle_profile | 0.84 | 0.87 | 0.87 | 3.76 | 163 |

On the 20 questions that full_history answered: full_history 0.73, no_memory 0.70, oracle_profile 0.92.

**Differences on day 10 (95% interval)**
- text_profile - no_memory: +0.16 (0.05 to 0.27)
- same_situation_history - no_memory: +0.15 (0.03 to 0.28), exactly 0.1515 against a bar of 0.15
- same_situation_no_one_offs - same_situation_history: +0.13 (0.03 to 0.22). Room for H2
- retrieval - retrieval_unfiltered: +0.01 (-0.06 to 0.07). No support for H3 on this user. Unfiltered retrieval
  already picks the right situation 72% of the time, and half the questions got identical conversations.

**What this meant for M4 and M5**
1. **Recent one-offs mislead the teacher.** Casual emails on day 10: 5 of 12 with history, 0 of 12 without one-offs.
   On day 7 an earlier casual one-off was already followed by a formal email, and nothing went wrong.
2. **Section 9.3 has a flaw.** `w_i = max` over patterns gives d10e3 full weight even with a perfect grader, because
   the casual one-off shares the conversation with a real cue (detailed). d07e1 has the same problem, so 2 of
   dev0's 9 one-off conversations slip through. Changed to `w_i = min` in M5.
3. **Dropping whole conversations has a cost.** Without one-offs, JavaScript use on day 10 falls from 11 to 9 of 16,
   because two of the dropped coding conversations also contain JavaScript.
4. **Drift is the biggest risk for H1.** One day after the change, JavaScript use is 2 of 16 for the teacher and 15
   of 16 for the text profile. Section 15's fallback (weight recent days higher) may be needed.
5. **The M4 bar is as high as the teacher.** `ours_all` needs +0.15 on day 10 and its teacher reaches +0.1515. A
   perfect copy could miss. Report the adapter against its teacher as well.
6. **Quality.** The teacher loses 0.39 (0.18 to 0.61) against no_memory, and M4 allows 0.30. Roughly 80% of the
   oracle's answers and 45% of the teacher's look cut off at 600 tokens, against 30% with no memory (estimated from
   how the text ends). Uncut answers score higher in nearly every condition.
7. Tagging: 93% of conversations and 98% of test questions are tagged correctly.

---

## M4: Training the adapter (first run Dec 23, 2026)

**Status:** first run on `dev0` finished. **1 of 3 acceptance checks passed.** One user, one run, 100 steps,
no filter. The filtered adapter (M5) still failed two checks, which Jayden accepted as known limits on Dec 24.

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
- **d07e1 and d10e3 are exactly the two conversations that `w_i = max` would let through** (see M3). This is
  now stronger evidence for `min`.
- Limit to expect: even without any one-offs, the teacher's day-7 coding structure is only 0.25, and 0.50 on day 10.

**Why quality dropped** (Dec 24: too strong. Ignoring cut-offs, the drop is still 0.42. See M5.)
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
on a smaller GPU and continued on another after day 4. Since M5, the log records the GPU.

**Done**
- `consolidation.py`: picks each night's requests (`pick_requests`), asks the teacher (`ask_teacher`), trains
  (`consolidate`). Gating is one function, `gating_weights`, so M5 only has to add modes there.
- `llm_clients.py`: `HFBaseModel` trains, saves, loads and uses LoRA adapters. The teacher's sampled answers are
  cached, with a note on whether each one finished.
- `run.py --part ours_all`: 10 nights, tests on days 4, 7 and 10. Adapters and results are saved on every test day, so
  a stopped session continues there. They are only reused with exactly the same settings, data and
  `TRAINING_VERSION`. `--set train_steps=50` tries other settings in their own folder, on `dev0` only (R5).
- `report.py`: `adapter_checks`, `over_time`, `nights`, `teacher`.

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

---

## M5 and M6: Patterns, grader, gating and the hybrid (run on dev0 Dec 24, 2026)

**Status:** finished on `dev0`. The filtered adapter has the lower one-off rate that the plan expected. **It still fails
two of M4's checks (quality and structure).** Jayden accepted both as known limits and froze the settings on Dec 24.

**Results on `dev0` (L4 GPU, 30 steps, 66 questions, one run)**

| condition | day 4 | day 7 | day 10 | quality | quality, ignoring cut-offs | one-offs applied, day 10 |
|---|---|---|---|---|---|---|
| no_memory | 0.58 | 0.58 | 0.58 | 4.26 | 4.42 | 0.28 |
| text_profile | 0.68 | 0.74 | 0.73 | 3.88 | 4.21 | 0.33 |
| same_situation_history | 0.94 | 0.75 | 0.73 | 3.86 | 4.02 | 0.28 |
| ours_all | 0.89 | 0.85 | 0.77 | 3.79 | 3.98 | 0.33 |
| **ours_rep_grader** | **0.94** | 0.76 | **0.87** | 3.92 | 4.03 | **0.17** |
| ours_rep_grader_pre | 0.85 | 0.71 | 0.85 | 3.82 | 3.94 | 0.17 |
| ours_rep_grader_hybrid | 0.88 | 0.81 | 0.77 | 3.80 | 3.98 | 0.33 |

| ours_rep_grader minus | day 4 | day 7 | day 10 |
|---|---|---|---|
| ours_all (H2) | +0.05 (-0.02 to 0.13) | **-0.09 (-0.17 to -0.02)** | **+0.10 (0.04 to 0.17)** |
| text_profile (H1) | +0.26 (0.19 to 0.34) | +0.03 (-0.09 to 0.13) | **+0.13 (0.04 to 0.22)** |
| same_situation_history | +0.00 | +0.02 | +0.14 (0.07 to 0.22) |

- **Steps:** `ours_all` with 30 against 100 steps: -0.04 on day 10, so 30 is kept (rule: at most 0.05 worse). The final
  loss is about 0.3 instead of 0.01. Against `ours_all` with 100 steps, the filter's gain is +0.06 (-0.02 to 0.14).
- **H2 is a trade-off.** Tone in work emails: 12 of 12 formal, 5 of 12 without the filter. But drift is slower: JavaScript
  in 7 of 16 answers on day 7, against 13 of 16. Mean over the three test days: +0.02. Report all days, not just day 10.
- **Hybrid minus the same adapter without it:** +0.04, +0.10 (0.01 to 0.19), -0.08 (-0.17 to 0.02). On day 10, all 12 work
  emails retrieved d10e3, the casual one-off, and 10 came out casual. The buffer isn't filtered. An idea for the full
  run: also apply the pattern weights to the buffer.
- **Quality:** cut-offs were only a small part of the drop, so the explanation in M4 was too strong. The adapter
  equals its teacher (+0.02, -0.21 to 0.24). oracle_profile loses 0.53, text_profile 0.21. The cause isn't known.
- **Structure:** 0.85, 0.25, 0.50. Coding ends at 0.25, learning at 0.88. The teacher was already at 0.17 in coding on
  night 5, before any structure one-off. dev0 shows this preference in coding only twice.

**Patterns on `dev0`**
- All 86 cues of the answer key were found, none missed and none invented. 13 patterns.
- Final scores: 6 stable habits 0.50 to 0.95, 6 one-offs 0.03 to 0.15, outdated Rust 0.12. AUROC 1.00, precision and
  recall 1.00 at 0.5. One user and 12 patterns, so this is encouraging, not proof.
- Weights on night 10: 0.05 for the 9 one-off conversations, 0.80 for the other 51. With `max`: 0.24 and 0.87.
- Drift: Rust 0.83 (night 5), 0.40 (6), 0.15 (7). JavaScript 0.25 (6), 0.67 (7), 0.82 (9).
- Weak spots: formal emails drop to 0.50 on night 10, after the second casual one-off that same day. Learning and
  planning conversations only get 0.13 to 0.15 on night 1, and learning stays at 0.13 on night 2. A slow start is
  expected.
- The conversations were checked for findable cues when they were generated, so this is easier than real chats.

**Approved by Jayden on Dec 23:** (1) `w_i = min` over patterns, (2) a second quality rating that ignores cut-offs,
(3) trying 30 training steps on `dev0`.

**Done**
- `patterns.py`: one Claude Sonnet call per night finds the wishes, one call per pattern grades it. Saved per night in
  `data/<user>/patterns.json` and tracked by git, so Colab trains on exactly the patterns that were reviewed. Causal:
  night 3 uses days 1 to 3 only. Changing a prompt or the conversations invalidates the file.
- `consolidation.gating_weights`: `rep` = min(1, count / 3), `rep_grader` = that times the score, worst pattern counts,
  0.1 without any pattern.
- `run.py --part ours_rep_grader`: one adapter, tested alone, before the night's training (`_pre`), and as the hybrid.
- `rate_quality.py` and a new column `quality_ignoring_cuts`. The old rating stays, and both are reported.
- `report.py`: patterns with their true labels, AUROC, weights of one-offs against the rest, `chosen_setting`.
- The training log now records the GPU.
- Fixed after the first Colab try: one quality rating ran into its 300-token limit and stopped the script. Incomplete
  replies from Claude are now asked for again (up to 3 times), the limit is 1,000, and a rating that still fails is left
  empty instead of stopping the run.

**Deviations from the plan**
1. The grader also sees patterns that want the opposite, and an old pattern is graded again when its opposite appears.
   The plan only grades patterns seen that day, so an outdated one (Rust after day 6) would keep its high score.
2. If Claude puts a wish into a pattern from another kind of task, but the user has wanted the opposite in this one,
   the code starts a new pattern. Otherwise a relaxed work email would count as the "relaxed in chats" habit.
3. Each pattern is matched to the answer key by Claude Haiku, from its description. Outdated patterns are left out of
   the AUROC, because "habit or one-off" doesn't fit them.
4. The hybrid (M6) runs together with M5, because it uses the same adapter.

**Best case, calculated from the answer key (not a result):** with perfect patterns and sensible scores, one-offs get an
average weight of 0.03 to 0.12, and the others about 0.85 from night 3 on. With `max`, one-offs get 0.21 to 0.29 from
day 7 on.

**Rules set before the run**
- 30 steps replace 100, unless `ours_all` follows over 0.05 fewer preferences on day 10.
- Prompts in `patterns.py` may change while looking at `dev0`, never because of a test user (R5).
- The original quality check stays a check. The new rating is an extra row.

---

## M7: Final runs (finished Dec 24, 2026)

**Status:** finished. All nine parts ran on an A100 with the frozen settings. Results and conclusions:
`outputs/report.md`.

| rule | day 10 | users | average of all test days | supported |
|---|---|---|---|---|
| H1, not worse than text_profile | +0.04 (-0.02 to 0.10) | -0.01, 0.00, +0.12 | +0.04 (0.00 to 0.08) | yes, matches |
| H2a, one-offs applied less often | +0.04 (-0.04 to 0.11) | +0.06, 0.00, +0.06 | -0.02 (-0.06 to 0.03) | no |
| H2b, standard questions not worse | -0.02 (-0.06 to 0.02) | +0.04, -0.10, -0.01 | +0.01 (-0.02 to 0.03) | unclear |
| H3, situation filter helps retrieval | +0.07 (0.02 to 0.11) | +0.08, +0.02, +0.09 | +0.04 (0.01 to 0.07) | yes |

- The four tests were recalculated with separate code and gave the same numbers.
- The filter worked as designed: one-off conversations per teacher prompt fell from about 0.9 to 0.04, and AUROC is 1.00
  for all three users. It also cut real conversations from about 5.9 to 4.6 per prompt.
- M4's checks for the filtered adapter: gain passes for all users (+0.27, +0.41, +0.42), largest drop passes for all
  (at most 0.25). Quality: -0.15, -0.33, -0.33 (two fail), ignoring cut-offs -0.35, -0.41, -0.62 (all fail).
- Every adapter was trained once, so the intervals don't include luck in training.

**Frozen by Jayden on Dec 24, 2026:** 30 training steps, all other settings in `config.py`, all prompts, and the
questions, conversations and training prompts of `test1` to `test3`. `tests/test_m7.py` fails if a setting or prompt
changes. He accepted two failed M4 checks on `dev0` as known limits (quality and the largest drop of one preference).

**Rules, fixed before any test user ran** (also at the top of `final_report.py`)
- H1: `ours_rep_grader` - `text_profile`, all questions, day 10. Beats: 95% interval above 0. Matches: above -0.05.
- H2: `ours_rep_grader` - `ours_all`, day 10. Needs both: one-off application rate with the interval below 0, and
  adherence on standard questions with the interval above -0.05.
- H3: `retrieval` - `retrieval_unfiltered`, day 10, interval above 0.
- The average over the three test days is always reported next to day 10.
- Intervals: questions resampled within each user, every user counts the same. They don't cover differences between
  users, so every user is also shown separately.

**What `dev0` would predict (it doesn't count as evidence):** H1 +0.13. H2: one-offs applied 0.17 against 0.33, a good
day 10 and a worse day 7. H3 +0.01, so probably no support.

**Done**
- `patterns.py --user test1 test2 test3` runs several users in a row.
- `run.py` skips finished parts, and refuses to replace results that were made with other settings.
- `final_report.py`: hypotheses, scores with mean and standard deviation, each user, kinds of preferences, mistakes, full
  history, grader, known limits, training cost, four figures, example answers.
- Section 12 of the notebook.

**One change after the freeze (Dec 24, 2026)**
- During the first Colab try, Claude wrote a text profile of 172 words three times in a row (limit: 150, up to 165
  accepted). That stopped the baselines of one test user. The change was made before any test result was reviewed.
- The prompt and the limit stay the same. Claude now gets 8 tries instead of 3. Only if all fail, it's asked to shorten its
  last version. This only affects the text profile, our main rival.
- The judge and the tagger also get 8 tries. Their prompts are unchanged.

**Deviations from plan section 14**
- The grader figure shows every pattern's score instead of a ROC curve. AUROC, precision and recall are in the table.
- H3 is a row in the hypothesis figure, and the scores per preference are in a table, so there are four figures.
- Pattern snapshots are in `data/<user>/patterns.json` instead of a parquet file.
- Example answers are in their own file.
