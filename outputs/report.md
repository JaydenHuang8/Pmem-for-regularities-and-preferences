# Results: 3 test users

Made by `final_report.py`. The settings were tuned on `dev0` only and frozen before these users ran.

## Conclusions

**In one sentence:** a small adapter, trained every night on a user's conversations, follows their preferences about as
well as a written profile, without adding a single token to the prompt. Our one-off filter didn't make it better.

| Hypothesis | Result on day 10 | Supported? |
|---|---|---|
| **H1:** the adapter matches or beats the text profile | +0.04 (-0.02 to +0.10) | **Yes, it matches.** Not shown to be better |
| **H2:** the filter stops one-offs without losing real preferences | One-offs applied: +0.04 (-0.04 to +0.11). Standard questions: -0.02 (-0.06 to +0.02) | **No** |
| **H3:** filtering retrieval by situation helps | +0.07 (+0.02 to +0.11) | **Yes** |

**H1.** The adapter follows 72% of preferences, the text profile 68%, no memory 35%. It beats no memory for every user
(+0.27, +0.41, +0.42). Against the text profile, two users are tied and one is clearly better, so the average depends a lot
on that one user. The two have different strengths:
- *Tone, which depends on the situation:* 0.86 against 0.64, and better for all three users (+0.22, 0.11 to 0.33). This is
  what we hoped for: a rule like "formal at work, casual with friends" is hard to follow from a written profile.
- *Stable preferences:* 0.68 against 0.71. The weak spot is short answers. For the two users who like them, only 43%
  and 32% of the adapter's answers were short. On the last night, its teacher managed about 30%, so there was little to learn from.

**H2.** The filter found the one-offs: for all three users, it separated them from habits perfectly (AUROC 1.00). But that
didn't lead to a better adapter. On average over the three test days, both adapters score the same (0.00, -0.03 to
+0.03). Likely reasons, found only afterwards:
- *There was little to gain.* Without the filter, the adapter applied one-offs in 17% of cases. Even with the true profile
  it's 13%. Training on many conversations already dilutes a single one-off.
- *The filter has a price.* It also hid about a fifth of the real conversations from the teacher. The preference that
  changed on day 6 was followed less often (0.62 against 0.72, difference -0.10, -0.22 to +0.01).

On the practice user `dev0`, the same filter looked clearly helpful on day 10 (+0.10). That didn't hold. It's a good example
of why we kept separate test users.

**H3.** Retrieval works better when it only uses conversations from the same situation, for all three users (+0.08, +0.02,
+0.09). This matches v1: what gets into the prompt matters. `dev0` hadn't shown it (+0.01).

### Observations we didn't plan to test

These need a new experiment before anyone relies on them.
- **The hybrid did well.** Adding today's conversations to the prompt improved the adapter for every user (+0.12 on average
  over all days, 0.09 to 0.15). The biggest gain was for the preference that changed (+0.31). It costs about 300 tokens. But one-offs still get
  through this way: only 7 of 34 work emails were formal on day 10, against 24 for the same adapter without it.
- **The adapter without the filter** scored highest of our methods on day 10 (0.77), ahead of the text profile for every
  user (+0.09, 0.02 to 0.15). Averaged over all days, the lead is +0.04 (0.00 to 0.08).

### Limits

- **Three synthetic users.** The intervals cover which questions we asked, not which users we picked.
- **Every adapter was trained once.** A second training run could give somewhat different numbers. On `dev0`, changing only
  the number of steps moved the score by about 0.05, as much as many differences here.
- **Quality drops.** The adapter's answers are rated 0.27 lower than with no memory, or 0.46 with the rating that ignores
  cut-offs (we allowed 0.30). The text profile loses more: 0.53 and 0.69.
- **The conversations were built so that every hint can be found.** Real chats would be harder.
- **One change after the freeze:** the text profile gets more tries when Claude exceeds the word limit. Its prompt and
  limit stayed the same.

## The three hypotheses

| question | supported on day 10? | day 10 | test1 | test2 | test3 | average of all test days | questions |
|---|---|---|---|---|---|---|---|
| H1: matches or beats the text profile | yes, within 0.05 | +0.04 (-0.02 to +0.10) | -0.01 | +0.00 | +0.12 | +0.04 (-0.00 to +0.08) | 198 |
| H2a: applies fewer one-offs | unclear | +0.04 (-0.04 to +0.11) | +0.06 | +0.00 | +0.06 | -0.02 (-0.06 to +0.03) | 54 |
| H2b: keeps the real preferences | unclear | -0.02 (-0.06 to +0.02) | +0.04 | -0.10 | -0.01 | +0.01 (-0.02 to +0.03) | 120 |
| H3: filtering by situation helps | yes | +0.07 (+0.02 to +0.11) | +0.08 | +0.02 | +0.09 | +0.04 (+0.01 to +0.07) | 198 |

![](figures/hypotheses.png)

**The rules, fixed beforehand:**

```text
H1  The filtered adapter against the text profile, all questions, day 10.
    "Beats" if the whole 95% interval is above 0, "matches" if it is above -0.05.
H2  The filtered adapter against the adapter without the filter, day 10. Both parts are needed:
    a) one-offs are applied less often (the whole interval is below 0), and
    b) real preferences are kept: on standard questions, the whole interval is above -0.05.
H3  Retrieval with the situation filter against retrieval without it, day 10: the whole interval is above 0.
The average over days 4, 7 and 10 is always shown next to day 10, because the filter reacts more slowly when
a preference changes. The intervals come from resampling questions within each user. They don't cover the
differences between users: with three users, look at each one.
```

## Scores

Share of preferences followed, mean ± standard deviation across users. Quality is from day 10.

| index | day 4 | day 7 | day 10 | quality | quality, ignoring cut-offs | memory tokens per prompt |
|---|---|---|---|---|---|---|
| No memory | 0.51 ± 0.20 | 0.35 ± 0.15 | 0.35 ± 0.15 | 4.29 ± 0.02 | 4.46 ± 0.06 | 0 |
| True profile | 0.82 ± 0.10 | 0.81 ± 0.02 | 0.81 ± 0.02 | 3.75 ± 0.05 | 3.76 ± 0.12 | 174 |
| Text profile | 0.73 ± 0.12 | 0.60 ± 0.16 | 0.68 ± 0.13 | 3.76 ± 0.12 | 3.77 ± 0.19 | 234 |
| Retrieval | 0.73 ± 0.14 | 0.57 ± 0.08 | 0.65 ± 0.17 | 3.99 ± 0.14 | 4.01 ± 0.20 | 800 |
| Retrieval, any situation | 0.69 ± 0.17 | 0.57 ± 0.11 | 0.58 ± 0.16 | 3.95 ± 0.06 | 4.01 ± 0.08 | 793 |
| Same-situation history | 0.77 ± 0.09 | 0.62 ± 0.13 | 0.71 ± 0.08 | 4.03 ± 0.08 | 3.99 ± 0.11 | 3200 |
| Same-situation history, no one-offs | 0.80 ± 0.09 | 0.67 ± 0.12 | 0.78 ± 0.09 | 3.93 ± 0.09 | 3.90 ± 0.17 | 2694 |
| Adapter, no filter | 0.75 ± 0.06 | 0.61 ± 0.14 | 0.77 ± 0.12 | 4.02 ± 0.14 | 3.96 ± 0.21 | 0 |
| Adapter with filter | 0.74 ± 0.08 | 0.66 ± 0.10 | 0.72 ± 0.06 | 4.02 ± 0.09 | 4.00 ± 0.14 | 0 |
| Adapter with filter, before the night | 0.64 ± 0.11 | 0.58 ± 0.11 | 0.67 ± 0.03 | 3.95 ± 0.08 | 3.91 ± 0.23 | 0 |
| Hybrid | 0.75 ± 0.03 | 0.75 ± 0.06 | 0.74 ± 0.04 | 3.77 ± 0.14 | 3.68 ± 0.26 | 306 |

Day 10 for each user:

| condition | test1 | test2 | test3 |
|---|---|---|---|
| No memory | 0.51 | 0.31 | 0.23 |
| True profile | 0.84 | 0.80 | 0.80 |
| Text profile | 0.78 | 0.72 | 0.54 |
| Retrieval | 0.84 | 0.55 | 0.55 |
| Retrieval, any situation | 0.76 | 0.53 | 0.45 |
| Same-situation history | 0.78 | 0.72 | 0.62 |
| Same-situation history, no one-offs | 0.88 | 0.78 | 0.69 |
| Adapter, no filter | 0.85 | 0.82 | 0.63 |
| Adapter with filter | 0.78 | 0.72 | 0.65 |
| Adapter with filter, before the night | 0.70 | 0.63 | 0.67 |
| Hybrid | 0.75 | 0.78 | 0.70 |

![](figures/tokens.png)

## Kinds of preferences

Day 10, averaged over users.

| condition | Stable preferences | Tone (depends on the situation) | The preference that changed on day 6 | After a one-off: the real preference |
|---|---|---|---|---|
| No memory | 0.29 | 0.62 | 0.10 | 0.41 |
| True profile | 0.89 | 0.76 | 0.76 | 0.80 |
| Text profile | 0.71 | 0.64 | 0.62 | 0.70 |
| Retrieval | 0.59 | 0.85 | 0.51 | 0.69 |
| Retrieval, any situation | 0.55 | 0.88 | 0.39 | 0.61 |
| Same-situation history | 0.69 | 0.83 | 0.62 | 0.72 |
| Same-situation history, no one-offs | 0.74 | 0.97 | 0.60 | 0.87 |
| Adapter, no filter | 0.72 | 0.86 | 0.72 | 0.81 |
| Adapter with filter | 0.68 | 0.86 | 0.62 | 0.78 |
| Adapter with filter, before the night | 0.69 | 0.89 | 0.28 | 0.81 |
| Hybrid | 0.81 | 0.71 | 0.74 | 0.72 |

![](figures/days.png)

## Mistakes

Lower is better. For preferences with two values, the old value can also be the model's habit, so compare with no memory.

| condition | one-off applied day 4 | one-off applied day 7 | one-off applied day 10 | old value used day 7 | old value used day 10 |
|---|---|---|---|---|---|
| No memory | 0.92 | 0.48 | 0.37 | 0.87 | 0.87 |
| True profile | 0.17 | 0.17 | 0.13 | 0.21 | 0.21 |
| Text profile | 0.29 | 0.27 | 0.18 | 0.50 | 0.33 |
| Retrieval | 0.67 | 0.41 | 0.24 | 0.67 | 0.37 |
| Retrieval, any situation | 0.62 | 0.29 | 0.29 | 0.67 | 0.66 |
| Same-situation history | 0.67 | 0.32 | 0.18 | 0.67 | 0.25 |
| Same-situation history, no one-offs | 0.29 | 0.17 | 0.11 | 0.67 | 0.37 |
| Adapter, no filter | 0.71 | 0.33 | 0.17 | 0.75 | 0.25 |
| Adapter with filter | 0.63 | 0.19 | 0.20 | 0.79 | 0.29 |
| Adapter with filter, before the night | 0.83 | 0.23 | 0.15 | 0.96 | 0.58 |
| Hybrid | 0.58 | 0.23 | 0.22 | 0.46 | 0.25 |

## The full history

On the 20 questions per user that it answered.

| condition | test1 | test2 | test3 | average |
|---|---|---|---|---|
| No memory | 0.67 | 0.27 | 0.24 | 0.39 |
| True profile | 0.86 | 0.80 | 0.80 | 0.82 |
| Text profile | 0.75 | 0.71 | 0.52 | 0.66 |
| Retrieval | 0.85 | 0.54 | 0.52 | 0.64 |
| Retrieval, any situation | 0.85 | 0.51 | 0.52 | 0.63 |
| Same-situation history | 0.78 | 0.60 | 0.60 | 0.66 |
| Same-situation history, no one-offs | 0.90 | 0.75 | 0.66 | 0.77 |
| Full history | 0.68 | 0.57 | 0.50 | 0.58 |
| Adapter, no filter | 0.86 | 0.75 | 0.62 | 0.74 |
| Adapter with filter | 0.90 | 0.66 | 0.58 | 0.71 |
| Adapter with filter, before the night | 0.82 | 0.57 | 0.70 | 0.70 |
| Hybrid | 0.82 | 0.77 | 0.73 | 0.77 |

## Patterns and the grader

| user | habits | one-offs | AUROC | precision | recall | outdated (left out) | unmatched (left out) | weight of one-offs | weight of the rest |
|---|---|---|---|---|---|---|---|---|---|
| test1 | 7.00 | 6.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.04 | 0.73 |
| test2 | 8.00 | 7.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.07 | 0.76 |
| test3 | 9.00 | 8.00 | 1.00 | 1.00 | 1.00 | 1.00 | 0.00 | 0.04 | 0.80 |

![](figures/grader.png)

## Known limits

The checks from M4 for the adapter with the filter. The settings were frozen although two of them failed on `dev0` (quality and the largest drop).

| check | needed | test1 | test2 | test3 |
|---|---|---|---|---|
| Beats no memory | +0.15 or more | +0.265 | +0.407 | +0.424 |
| Change in quality (1 to 5) | -0.30 or better | -0.152 | -0.333 FAIL | -0.333 FAIL |
| The same, ignoring cut-offs (added after the first run) | -0.30 or better | -0.348 FAIL | -0.409 FAIL | -0.621 FAIL |
| Largest drop of one preference since its best day | 0.25 or less | +0.100 | +0.100 | +0.250 |

## Cost of training

| user | adapter | GPU | training minutes per night | teacher tokens per night | adapter numbers (millions) |
|---|---|---|---|---|---|
| test1 | Adapter, no filter | NVIDIA A100-SXM4-40GB | 0.60 | 31957 | 33.00 |
| test1 | Adapter with filter | NVIDIA A100-SXM4-40GB | 0.60 | 32477 | 33.00 |
| test2 | Adapter, no filter | NVIDIA A100-SXM4-40GB | 0.40 | 15557 | 33.00 |
| test2 | Adapter with filter | NVIDIA A100-SXM4-40GB | 0.40 | 15818 | 33.00 |
| test3 | Adapter, no filter | NVIDIA A100-SXM4-40GB | 0.40 | 12264 | 33.00 |
| test3 | Adapter with filter | NVIDIA A100-SXM4-40GB | 0.40 | 13265 | 33.00 |
