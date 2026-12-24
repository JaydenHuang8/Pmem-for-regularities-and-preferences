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
