# M2: Test questions and judge (started Dec 22, 2026)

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
- 99 tests pass. The label page was tested in a real browser.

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
  M4 teacher many more. **The scale in section 12 has to shrink before M3.** Agree on it with Jayden.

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
- So the drop in emails can't be blamed on other situations alone. H3 stays open until M3.
- Added `same_situation_no_one_offs` (uses the answer key): the upper limit for H2.
- Quality: 4.12 with no memory, 3.68 with history, 3.39 with the profile, still at 400 tokens. Check at 600.

**A flaw in the plan, to fix in M4 and M5.** Section 9.4 samples episodes by weight until 6,000 tokens are full.
All conversations of one situation are only about 3,600 to 4,700 tokens, so every one would always be included
and the gating weights would do nothing. Instead, include each episode with probability equal to its weight.

**Speed test** (`benchmark.py`, A100 40 GB, Colab Pro, Dec 23). Short answer 0.4 s, same-situation 2.5 s, full
history 11.0 s, LoRA step 0.8 s, peak 38.8 GB. The peak is close to the limit: use a smaller micro-batch or
checkpointing in M4. Bigger GPUs now get bigger batches, and GPUs with bf16 use it. Saved answers from bf16 and
fp16 are kept apart.

**Scale, decided by Jayden on Dec 23:** a quick run now with 3 test users, a full run later. See `SCALES` in
`config.py`. Quick: days 4, 7, 10; adapters `all` and `rep_grader`; 80 examples and 100 steps a night;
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
