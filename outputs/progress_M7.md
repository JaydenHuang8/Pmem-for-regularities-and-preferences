# M7: Final runs (code ready Dec 24, 2026)

**Status:** settings frozen, code finished and rehearsed with three fake users. No test user has run yet.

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
- Section 12 of the notebook. 148 tests pass.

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
