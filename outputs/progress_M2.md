# M2: Test questions and judge (started Dec 22, 2026)

**Status:** code finished and tested with fake models. Still needed: the real test questions, the Colab run,
and Jayden's 30 labels.

**Done**
- `eval_gen.py`: 66 test questions per user (40 standard, 18 one-off, 8 drift) and 100 training prompts.
  Test topics and training topics are separate lists. Overlap is checked by shared words here (limit 0.5;
  unrelated real requests reach at most 0.16) and by bge-small in Colab (limit 0.9, R6).
- `judge.py`: blind judge plus rule-based checks. `validate_judge.py`: acceptance checks, report, label page.
- Qwen now answers in batches, splits a batch that doesn't fit in memory, and saves finished answers, so a
  stopped Colab run can continue. On a tiny stand-in model, batched answers equal one-by-one answers.
- The cache no longer pays twice for identical requests made at the same moment.
- 67 tests pass. The label page was tested in a real browser.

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
