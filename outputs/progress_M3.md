# M3: Baselines (finished Dec 23, 2026)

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

**What to carry into M4 and M5**
1. **Recent one-offs mislead the teacher.** Casual emails on day 10: 5 of 12 with history, 0 of 12 without one-offs.
   On day 7 an earlier casual one-off was already followed by a formal email, and nothing went wrong.
2. **Section 9.3 has a flaw.** `w_i = max` over patterns gives d10e3 full weight even with a perfect grader, because
   the casual one-off shares the conversation with a real cue (detailed). d07e1 has the same problem, so 2 of
   dev0's 9 one-off conversations slip through. Proposed: `w_i = min` over patterns.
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
