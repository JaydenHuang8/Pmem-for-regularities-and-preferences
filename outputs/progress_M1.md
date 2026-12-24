# M1: Synthetic user generator (Dec 22, 2026)

**Status: accepted.** `dev0` has 60 conversations (third run, $0.44). Every quality check passes, the agent
read all 60, and Jayden approved the samples on Dec 22, 2026. `dev0` is frozen: don't regenerate it.

**Done**
- `data_gen.py`: profile, schedule, requests, conversations, quality report, review file.
- The three approved plan changes (hybrid timing, one-off scoring, old-value field), with tests.
- `WALKTHROUGH.md`, to be updated after every milestone.
- 35 tests pass. The stub run of `dev0` passes every quality check.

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

**To watch in M2:** `dev0` likes detailed answers, and "detailed" means only 100 to 140 words here. Qwen may
write that much or more by default, so verbosity may leave little room above `no_memory`.

These are prompt and schedule details. Hypotheses, conditions and profiles are unchanged. The agent's
shell can't reach the Claude API, so everything that calls Claude runs in Jayden's terminal.

**Details the plan left open**
- One-offs never fall on the drifting dimension, where they would look like the drift.
- The drifting dimension gets at least 3 cues before and 3 after the change.
- Tone gets at least 4 cues in each of its three situations.
- Apart from planned cues, the first reply matches the user's other preferences.
- Added a blind check: Haiku reads each cue without the answer key and must match it.
- Conversations stay under 1,500 characters up to the cue, to fit the 400-token cut. To be
  confirmed with the real Qwen tokenizer in M2.

**Approved by Jayden on Dec 22, 2026 and implemented**
- A preference never changes to the model's likely default (detailed, Python, explanation first,
  bullets). This changed `dev0` (now Rust to JavaScript), `test1` and `test3` (reversed). For
  two-value preferences the old value is then the default, so read the stale rate against `no_memory`.
- GPU work moves to Colab (T4), because the local GPU is an RTX 3050 Laptop with 4 GB.

**Colab setup**
- `colab.ipynb`: code from GitHub, key from Colab Secrets, results and cache on Google Drive through
  `PMEM_OUTPUT_ROOT`. Not run in Colab yet.
- Synthetic users moved from `outputs/<user>/` to `data/<user>/`, which git tracks.
- The Qwen wrapper was tested on CPU with a tiny random Qwen2 model. That exposed the
  `repetition_penalty` in Qwen's default settings, which made "greedy" answers not greedy. Now 1.0.
- For M3 and M4: long runs must be able to resume, because Colab sessions end.

**To watch in M3:** formal work emails are probably the default too, so that branch of the tone
preference may leave little room to beat `no_memory`.

**Test users (generated Dec 23, 2026, $1.72 for conversations and questions). Frozen: don't regenerate.**
- `test2` passes every check. `test1` has 3 flagged conversations (d01e1, d02e5, d10e0) and `test3` has 1
  (d10e4). In all four, the planned cue is clear and the checker read one extra cue. In d10e0 and d10e4 the
  extra cue matches the user's real preference anyway. Accepted as they are.
- The agent read the follow-up message in all 180 conversations: no stated rules, no copied instructions.
- `test3` changes to `example_first` on day 6. In coding, Qwen often shows code first by default, so half of
  its drift probes may look right without any memory. Read them against `no_memory`.
- Nothing may be tuned on these users. Only data quality was checked, not scores.
