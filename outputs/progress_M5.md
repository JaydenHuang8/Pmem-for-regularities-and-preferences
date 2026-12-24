# M5: Patterns, grader and gating (patterns done Dec 23, 2026)

**Status:** `patterns.py` has run on `dev0` with Claude ($0.35). Reviewed and accepted without changing the prompts.
Next: section 11 of the notebook.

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
