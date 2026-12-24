# M5: Patterns, grader and gating and hybrid (M6), run on dev0 Dec 24, 2026

**Status:** finished on `dev0`. The filtered adapter has the lower one-off rate that the plan expected. **It still fails
two of M4's checks (quality and structure).** Freezing the settings for M7 anyway is Jayden's decision.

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
- **Quality:** cut-offs were only a small part of the drop, so the explanation in progress_M4 was too strong. The adapter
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
- The training log now records the GPU. 132 tests pass.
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

**Look at first**
1. `patterns_review.md`: do the patterns make sense? Do all 9 one-off conversations get low weights?
2. `ours_rep_grader` against `ours_all` with the same number of steps (H2): coding structure and work-email tone.
3. Is learning slower on day 4? Everything has been seen only once or twice by then.
