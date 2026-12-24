# M3: Baselines (code ready Dec 23, 2026)

**Status:** code finished and tested with fake models. It runs in Colab after the base model is chosen, in the
same session as the final judge check. If the judge then fails against Jayden's labels, only the judging has to
be repeated: Qwen's answers are saved.

**Done**
- `run.py --user <id> --part baselines`: goes through all 10 days, tests on days 4, 7 and 10.
- `text_profile.py`: Claude Sonnet updates a profile of at most 150 words every night.
- `report.py`: tables for scores, preferences, situations, mistakes, ceilings and tagging accuracy.
- Tests check that no condition uses conversations from the future.

**Look at first when the results arrive**
1. `oracle_profile` >= the history conditions > `no_memory` (expected order).
2. `same_situation_history` - `no_memory` >= 0.15. If not, fix the teacher before M4.
3. `retrieval` - `retrieval_unfiltered` (H3).
4. Tagging accuracy. The true-tag variant was cut, so this is the only check on tagging.
