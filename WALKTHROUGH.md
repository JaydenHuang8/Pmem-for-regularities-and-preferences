# Walkthrough: what we've built so far, and why

This file explains each step of the project in plain language. It's updated after every
milestone, and every step ends with **Where we are now**.

| Step | Status |
|---|---|
| 0. Setup decisions | Done |
| 1. Scaffolding (M0) | Done |
| 2. Four fixes to the plan | Done |
| 3. Synthetic user generator (M1) | Done. You approved the conversations on Dec 22 |
| 4. Moving the GPU work to Colab | Done |
| 5. Test questions and judge (M2) | Done. You agreed with the judge on 27 of 30, and accepted one check that missed its bar by 0.002 |
| 6. Sizing the experiment | Done: a quick version now, the full one later |
| 7. Baselines (M3) | Done on `dev0` |
| 8. Training the adapter (M4) | First run done: the adapter learns, but 2 of 3 checks fail. Step 9 works on both |
| 9. Patterns and grader (M5) | Done on `dev0`, with the hybrid (M6). The filter helps on day 10 |
| 10. Final runs (M7) | **Done.** H1 and H3 are supported, H2 is not |

## The idea in one minute

A chat assistant can remember you in two ways. It can paste notes about you into every prompt,
which costs tokens each time. Or it can be trained a little, so that your preferences live in the
model itself.

This project tests the second way. A small add-on (a **LoRA adapter**) is attached to a frozen
model (Qwen3-4B-Instruct-2507) and trained a bit every "night" on that day's conversations. We then
check whether it follows the user's preferences without being shown any history.

The preferences are the hard kind:
- **Implicit:** the user never states them. They just keep asking for the same change.
- **Conditional:** the right answer depends on the situation, such as formal in work emails and
  casual with friends.

---

## Step 0: Setup decisions

| Choice | What we picked | Why |
|---|---|---|
| Model we test | Qwen3-4B-Instruct-2507 (we started with Qwen2.5-1.5B, see step 5) | Follows instructions well, and still trains on one GPU |
| Helper model | Claude, through the API | Writes the fake conversations and grades answers. It has to be stronger than the model being tested. |
| Search model | bge-small | Turns text into numbers, so similar conversations can be found |
| Where it runs | Your computer for everything that only needs Claude, Colab for everything that needs a GPU | Your laptop GPU has 4 GB of memory, which is very tight for this (see step 4) |

Your API key goes in `.env`. The `.gitignore` file tells git to skip `.env`, so the key can't be
committed by accident.

**Where we are now:** we know what we're building with. No code yet.

---

## Step 1: Scaffolding (M0)

**What it is.** The empty pipeline: every part exists in a simple form and is connected to the
next one. Nothing is learned yet.

**Why do this first.** If something breaks later, we want to know it's the new part and not the
plumbing. It also means mistakes are found before they cost GPU time or money.

**How one run works:**

1. A day's conversations go into the **episode store**. Each gets a situation tag, such as `coding`.
2. At night, **consolidation** trains the adapter on that day's conversations.
3. On checkpoint days, every **condition** answers the same test questions. A condition is one way
   of remembering: no memory, retrieval, full history, our adapter, and so on.
4. The **judge** marks whether each answer follows the user's true preferences.
5. Every answer becomes one row in `results.parquet`, along with exactly what was in the prompt.

**Two ideas worth knowing:**
- **Stubs** are fake models that give instant canned answers. They let us test the plumbing for free.
  Any score they produce is meaningless.
- **The cache** saves every Claude answer to disk. If you run the same step twice, the second run
  is free.

**What we carried over from v1.** In v1, notes about the wrong person overrode correct knowledge.
So retrieval here only returns conversations from the same situation, conversations are never
deleted, and everything that enters a prompt is logged.

**Try it:** `python3 run.py --dry-run` should end with `Dry run OK: 18 rows`. That's 6 conditions
times 3 questions.

**Where we are now:** data flows from start to finish, but the user is a tiny handwritten one, the
models are fake, and training is a placeholder.

---

## Step 2: Four fixes to the plan

Building the pipeline exposed four problems in the plan. You approved a fix for each.

**1. When the hybrid is tested.** The hybrid combines the adapter with today's conversations, the
ones the adapter hasn't learned yet. The plan tested it after the night's training, when none are
left. It would have been identical to the adapter alone.
*Fix:* test the hybrid before that night's training, next to an adapter-only version tested at the
same moment (`ours_rep_grader_pre`). Comparing the two shows what today's conversations add.

**2. One-offs that haven't happened yet.** Some questions check whether a one-time request was
wrongly learned as a habit. On day 2, some of those requests are still in the future.
*Fix:* leave those questions out of the score until the one-off has happened.

**3. Spotting outdated answers.** One preference changes on day 6. The judge could say "doesn't
follow the new value" but not "still follows the old one".
*Fix:* the judge now records that too, from day 6 on.

**4. Which way preferences change.** The practice user's coding preference was going to change from
Rust to Python. A small model probably writes Python anyway, so a system that learned nothing would
have looked like it adapted.
*Fix:* a preference never changes *to* something the model probably does by default. When a preference
has only two values, that means it starts at the default. There, "still follows the old value" could
also mean "never learned anything", so we compare it with the no-memory score.

**Where we are now:** the experiment measures what it's supposed to measure. Still no real data.

---

## Step 3: The synthetic user generator (M1)

**What it is.** A program that invents a user with hidden preferences and writes 60 conversations
with them: 10 days, 6 per day.

**Why invent a user.** With a real person, we'd never know their true preferences for certain, so
we couldn't score anything. Here we choose them, so there's an answer key.

**The main design choice:** code decides *what* happens in each conversation, and Claude only
writes the words. That way the answer key is known before any text exists.

### 3a. Pick a hidden profile

This is the real profile the code picked for `dev0`, the user we practice on:

| Preference | Value | Applies in |
|---|---|---|
| verbosity | detailed | everything |
| code_language | Rust, then **JavaScript from day 6** | coding |
| structure | example first | learning, coding |
| format | prose | planning, learning |
| tone (conditional) | formal in work emails, casual in chat and planning | those three |

The change on day 6 is called **drift**. It tests whether the memory can update.

### 3b. Plan the 60 conversations

For each one, the code picks a situation and one or two **cues**. A cue is a hint about a
preference. It also makes 9 of the 60 contain a **one-off**, a one-time request that goes against
the profile. Four say so ("just this once") and five don't, which makes them harder to spot.

The code redraws the plan until every preference shows up often enough to be learnable: at least 6
times each, at least 4 per situation for tone, and at least 3 times both before and after the drift.

One-offs never use the drifting preference. A one-off there would look just like the change.
And a message that says "just this once" contains only the one-off, so those words can't be
mistaken for being about a real preference in the same message.

### 3c. Claude writes the words

First, Claude writes the opening requests, one per topic. Requests that give a preference away
("write a *short* email") are thrown out.

Then it writes each conversation. This example is made up to show the shape:

> **User:** Write a function that removes duplicate entries from a list of records.
>
> **Assistant:** *(answers in Python, which goes against this user's Rust preference)*
>
> **User:** could you redo that in Rust?

The answer key for it is `code_language = rust, real preference`. The user never says "I prefer
Rust". The system has to notice the pattern across many conversations.

Apart from the planned cue, the assistant's first reply matches the user's other preferences.
Otherwise the user's silence would wrongly suggest they were fine with something they dislike.

### 3d. Check the result

Bad conversations are rewritten automatically. The checks are:
- **No rules stated:** phrases like "always" or "I prefer" are rejected.
- **Replies look as planned:** code measures length, programming language and bullet points.
- **The cue is readable:** a second Claude model (Haiku) reads the conversation without the answer
  key and says what the user wants changed. It has to match the key exactly.
- **No leaked instructions:** the user and the assistant must not repeat phrases from the
  instructions we give Claude (see the first run below).
- **Not too long:** retrieval cuts conversations at 400 tokens, and the cue comes near the end. A
  long conversation could lose the very thing we want remembered.

### What the first real run taught us

The first run (Dec 22, $0.47) wrote 60 conversations, and 57 passed the automatic checks. Reading all
of them showed four problems, now fixed:

| Problem | Example | Fix |
|---|---|---|
| Users repeated our instructions (15 of 60) | "Maybe 100 to 140 words, with some background and a few extra tips" | Claude now gets plain wording for what the user wants, and copied phrases are rejected |
| Some users couldn't get "longer" across | They pasted a new first line, which says nothing about length. This caused all 3 failed checks. | That style is no longer used for length |
| "Just this once" also covered a real preference (3 of 60) | "Just this once, could you write it up formally, in paragraphs?" | Those messages now contain only the one-off |
| Some users gave a special reason | "My nodes actually live in a web page's script" | Users no longer give reasons. A reason makes a real preference look like a one-time need. |

A second run stopped partway, because one conversation kept failing its checks. That led to two more
fixes:
- **One bad conversation no longer stops the run.** The rest are finished and saved first. Claude is
  told why its last attempt was rejected, and rejected text is kept so problems can be looked into.
- **The same one-off appears at most twice per user.** Before, some users made the same "one-time"
  request up to 6 times. A system that learned it would have been right to, but marked wrong.

The lesson: automatic checks only find the problems you thought of. Reading the data finds the rest.

### Your turn

The third run (Dec 22, $0.44) passed every check. This is how it was made. **Don't run it again**, or
`dev0` will change:

```
bash setup.sh                                 # once
source ~/venvs/pmem/bin/activate.fish         # in every new terminal
python3 data_gen.py --user dev0
```

This part doesn't need a GPU, so it runs on your computer. Open these files in `data/dev0/`:
- `qc_report.md`: every check should say **pass**.
- `sample_episodes.md`: 10 conversations with their answer keys. For each one, ask: is the
  preference clear enough? Is it still unstated? Does it sound like a real person?

This review matters. If the hints are too vague, no memory system could learn them, and every
later result would be low for the wrong reason.

**Where we are now:** we have a practice user with 60 conversations and a known answer key. Claude has
read all of them, and you approved the 10 samples. M1 is finished. On Dec 23 you also generated the three test
users the same way, so all the conversations and test questions for the quick run exist.

---

## Step 4: Moving the GPU work to Colab

**What it is.** A notebook, `colab.ipynb`, that runs this same code on a free GPU from Google.

**Why.** Training needs room for the model plus its working memory. Your laptop GPU has 4 GB. Colab's
T4 has about four times as much, so we don't have to squeeze the model or shrink the experiment as
much. (The T4 is a GPU. Colab also offers TPUs, a different kind of chip that this code can't use.)

**How the pieces fit together:**

| What | Where it lives | Why |
|---|---|---|
| Code | GitHub | Colab downloads the latest version each time |
| Synthetic users | `data/`, on GitHub | Every machine tests exactly the same user |
| API key | Colab Secrets | The repo is public, so the key must never be in the notebook |
| Results and cache | Your Google Drive | Colab wipes its own disk when a session ends |

**A bug this step caught.** Qwen comes with a setting that discourages repeating words that are already
in the prompt. In our experiment, the prompt sometimes contains past conversations, so that setting
would have punished retrieval for using them. It's now off for every condition.

**Good to know:** free Colab sessions last at most 12 hours and also stop when idle, and a GPU isn't
always available. So the long runs in later steps will be built to pick up where they stopped.

### Your turn

1. Push the code to GitHub.
2. Open the notebook with the link in `README.md` and follow the notes at the top.
3. Copy the output of section 6 to Claude. It shows how fast Qwen runs, which tells us how long the
   full experiment will take.

**Where we are now:** the notebook is ready, but it hasn't been run in Colab yet. The Qwen code has only
been tested on a tiny stand-in model.

---

## Step 5: The test questions and the judge (M2)

**What it is.** Two things every later result depends on: the questions we test with, and the judge
that scores the answers.

**Why do this before training anything.** If the judge can't tell a formal email from a casual one, every
score after this is noise. It's much cheaper to find that out now.

### 5a. The test questions

There are 66 for each user, and they're frozen once written:

| Kind | How many | What it checks |
|---|---|---|
| Standard | 40 (8 per situation) | Does the answer follow all the preferences that apply? |
| One-off probes | 18 (2 per one-off) | Did the system wrongly learn a one-time request? |
| Drift probes | 8 | Does it follow the new preference after day 6? |

None of them hint at how the answer should look. "Write code that shuffles a deck of cards" doesn't say
which language, so only a system that remembers `dev0` would answer in JavaScript.

**Keeping the test fair.** We also write 100 training prompts for later. Their topics are completely
separate from the test topics. Two more checks look for questions that are too similar, first by shared
words and then by meaning.

**What reading them caught.** `dev0`'s questions passed the automatic checks, but Claude read them all and
fixed two things before they were used:
- A training prompt and a test question were both about rolling dice "for a tabletop game night". The
  shared-words check was too loose, so it's now stricter, and the training prompt was replaced.
- Two questions mentioned a web form and an account page. That hints at JavaScript, which is `dev0`'s
  language after day 6. Those words are gone, and new test questions aren't allowed to say where code runs.

### 5b. The judge

The answers are free text, so another model (Claude Haiku) reads them. **The judge is blind.** We don't ask
"is this answer formal, as it should be?", because that hints at the right answer. We ask "is this
formal, casual or neutral?", and our code compares the reply with the profile.

It also gives a quality score from 1 to 5. That will show us if training makes the answers worse overall.

### 5c. Testing the judge

Qwen answers every test question three times:

| Version | What Qwen is given | What we expect |
|---|---|---|
| `no_memory` | Nothing about the user | A middling score, whatever Qwen happens to do |
| `oracle_profile` | The user's true preferences | A high score |
| `wrong_profile` | The opposite of every preference | A low score |

**The judge passes if:**
1. The true profile beats no memory by at least 0.30.
2. The wrong profile does no better than no memory.
3. It agrees with you on at least 80% of 30 answers. You label them without seeing what it said.

We also compare it with simple rules: counting words, detecting the programming language, and spotting
lists.

**One thing to watch.** `dev0` likes detailed answers, and Qwen may write long answers anyway. The report
shows each preference separately, so we'll see where a memory system has room to help.

### 5d. What the first run showed

We ran it on Dec 22. The true profile beat no memory by only 0.22, so **the first check failed** (it needs
0.30). The second passed: the wrong profile did worse than no memory.

The judge isn't the problem. In the answers we read, its descriptions matched the text. The problem is that
Qwen2.5-1.5B mostly ignores the profile we give it:

| Told to... | Did it | Without being told |
|---|---|---|
| Write code in JavaScript | 16 of 16 | 1 of 16 |
| Give long answers | 41 of 44 | 34 of 44 |
| Start with an example | 9 of 20 | 4 of 20 |
| Be chatty (casual chat and planning) | 2 of 20 | 0 of 20 |
| Avoid lists when planning | 0 of 10 | 0 of 10 |

**Why this matters beyond the judge.** In M4, this same model is the *teacher*: it reads the user's history
and shows the adapter how to answer. If it can't follow preferences that are spelled out, it can't teach
preferences that are only hinted at.

**What we're doing about it.** We compare it with a stronger model, Qwen3-4B-Instruct-2507, which should still
fit on Colab's GPU. We fixed the rule before running anything: use the smallest model where the true profile
adds at least 0.30, and the full history adds at least 0.15. We are not lowering the bar to make the first
model pass.

### 5e. The model comparison

We ran both models twice on Dec 23. These are the final results. Each number is how much the score rose
compared with no memory:

| What the model was given | Needed | Qwen2.5-1.5B | Qwen3-4B |
|---|---|---|---|
| The true profile | +0.30 | +0.18 | **+0.32** |
| Past conversations from the same situation | +0.15 | +0.06 | **+0.21** |
| The full history, all situations mixed | (+0.15) | +0.02 | +0.04 |

**Qwen3-4B passes both tests, so we switched to it.** The second test was first defined with the full history,
and neither model passed that version. We changed it to same-situation history after the first run, because
that's closer to what the teacher sees.

### 5f. What fools the teacher: the most recent one-off

With past conversations in the prompt, Qwen3-4B got better almost everywhere, except in two places:

| | No memory | With past conversations | The last conversation in that situation |
|---|---|---|---|
| Work emails that came out casual (wrong) | 0 of 12 | 5 of 12 | A one-off: "make it sound relaxed" |
| Coding answers that explain first (wrong) | 6 of 12 | 10 of 12 | A one-off: "just this once, talk me through the idea first" |

The model seems to copy whatever happened last, even if the user said "just this once". This is the problem our
filter (H2) is meant to solve.

**A correction.** After the first run, we thought casual emails came from casual chats leaking in from other
situations. That can't be the whole story, because it also happens when the model sees only emails. Whether
filtering by situation helps (H3) is still open, and M3 tests it properly.

**What we added.** A new condition, `same_situation_no_one_offs`, removes the one-offs using the answer key. It
shows the most a perfect filter could gain.

**Two measuring problems we fixed along the way:**
- The judge can't count words. It called answers of 75 to 113 words "concise". Now it's told the length.
- Some answers were cut off in the middle of their code, and the rules then counted the code as text.

### Your turn

1. ~~Write the test questions.~~ Done on Dec 22 for $0.11. Don't run `eval_gen.py` for `dev0` again.
2. ~~Choose the base model.~~ Done on Dec 23.
3. Push the code, then open the Colab notebook on an A100 and press **Run all**.
4. Unpack both sets of results into your project folder, using the commands in the notebook.
5. Open `outputs/dev0/judge_check/label_answers.html` and label 30 answers. **Don't open
   `judge_answers.csv` first**, because it shows what the judge said.
6. Move the saved `my_labels.csv` into that same folder and run
   `python3 validate_judge.py --user dev0 --score`.

### 5g. The final judge check (Dec 23)

| Check | Needed | Result |
|---|---|---|
| The judge agrees with you | 80% | **90%** (27 of 30). Pass |
| A wrong profile scores no better than no memory | 0 or less | **-0.39**. Pass |
| The true profile beats no memory | +0.300 | **+0.298**. A miss, by 0.002 |

**Where you and the judge differed.** One daily schedule was half list, half paragraphs. One email was somewhere
between formal and neutral. One answer promised JavaScript but was cut off before any code appeared. None of
these points to a broken judge.

**About the miss.** The judge isn't what holds the score back. Casual chats already score 1.00 with no memory, so
nothing can be gained there. And in work emails, the true profile makes the model *worse* (0.67 against 0.83),
because it mixes "casual with friends" into emails.

You accepted this result on Dec 23.

**Where we are now:** we have a base model that can learn from past conversations, and a judge you agree with.

---

## Step 6: Sizing the experiment

**The problem.** Qwen3-4B is slower than the first model. With the original plan, we estimated more than 200
hours on Colab's free T4.

**What we measured.** With Colab Pro, we timed the A100 on real prompts (Dec 23):

| Work | Time on the A100 |
|---|---|
| One short answer | 0.4 s |
| One answer with same-situation history | 2.5 s |
| One answer with the full history | 11 s |
| One training step | 0.8 s |

At those speeds, the original plan would take about 37 hours and 197 compute units. Colab Pro includes about
100 units a month.

**What you decided.** A quick version now, and the full version later:

| | Quick (now) | Full (later) |
|---|---|---|
| Users | `dev0` + 3 test users | `dev0` + 4 test users |
| Test days | 4, 7, 10 | 2, 4, 6, 8, 10 |
| Adapters trained per user | 2: with and without the one-off filter | 4 |
| Training per night | 80 examples, 100 steps | 200 examples, 150 steps |
| Full history | Day 10, 20 questions | Every test day, all questions |

The quick version should take roughly 8 to 10 hours, or 45 to 55 units, plus tuning on `dev0`. All 60
conversations and all 66 test questions per user stay. Both sizes are settings in `config.py`.

**What we give up.** With 3 test users, the final averages are less certain. We also can't say how much of the
filter's effect comes from counting repeats and how much from the grader.

**One more change.** Answers can now be 600 tokens long instead of 400. About two thirds of Qwen3-4B's answers
were being cut off, which lowered their quality scores.

**Where we are now:** we know what we're running and what it should cost.

---

## Step 7: The baselines (M3)

**What it is.** The ways of remembering that need no training. They set the bar our adapter has to beat:

| Condition | What goes into the prompt |
|---|---|
| `no_memory` | Nothing |
| `oracle_profile` | The true preferences (the best case) |
| `text_profile` | A short profile that Claude rewrites every night. **Our main rival.** |
| `retrieval` | The 3 most similar past conversations from the same situation |
| `retrieval_unfiltered` | The 3 most similar, from any situation |
| `same_situation_history` | Up to 6,000 tokens of conversations from the same situation. Close to what our teacher sees |
| `same_situation_no_one_offs` | The same, without the one-offs. What a perfect filter could achieve |
| `full_history` | Everything |

**Keeping the rival fair.** The text profile is written by a strong Claude model. It's told to watch for
situations, one-time requests and changes over time. It isn't told which kinds of preferences exist, because a
real assistant wouldn't know that either.

**What we'll learn before training anything:**
1. How much room there is for memory to help (`oracle_profile` against `no_memory`).
2. How good our teacher is (`same_situation_history`). The adapter can't do much better than its teacher.
3. How much a perfect one-off filter could gain (`same_situation_no_one_offs`, which is H2's upper limit).
4. Whether filtering by situation helps (`retrieval` against `retrieval_unfiltered`, which is H3).

### The results on `dev0` (Dec 23)

Share of preferences followed. 1.00 is perfect:

| | Day 4 | Day 7 | Day 10 | Tokens per prompt |
|---|---|---|---|---|
| No memory | 0.58 | 0.58 | 0.58 | 0 |
| Text profile (our rival) | 0.68 | 0.74 | 0.73 | 244 |
| Retrieval | 0.90 | 0.67 | 0.73 | 911 |
| Same-situation history (our teacher) | 0.94 | 0.75 | 0.73 | 4,054 |
| The same, without one-offs | 0.92 | 0.77 | 0.85 | 3,191 |
| True profile | 0.84 | 0.87 | 0.87 | 163 |

This is one practice user, so these are hints and not conclusions.

**1. One-offs do real damage.** On day 10, removing them lifts the teacher from 0.73 to 0.85. Casual work emails
went from 5 of 12 to 0 of 12. That's good news for our filter (H2): there's something to gain.

**2. Changes of mind are the hardest part.** The user switched from Rust to JavaScript on day 6. On day 7, the
text profile already used JavaScript in 15 of 16 answers. The teacher still used Rust in 13 of 16. By day 10 it
used JavaScript in 11 of 16. The adapter learns from this teacher, so it may be slow too.

**3. The text profile struggles with "it depends".** On days 4 and 7 it correctly said that work emails should be
formal. Qwen still wrote 6 and then 4 of 12 emails casually. On day 10 the profile itself was wrong: a one-off had
fooled Claude too. This is where the adapter has a chance to win.

**4. No sign yet that filtering by situation helps (H3).** The difference is +0.01. Without the filter, 72% of the
retrieved conversations already came from the right situation, so there was little to fix.

**5. Following preferences costs some quality.** Every method scores 0.3 to 0.5 lower than no memory (on a scale of
1 to 5), except the full history. Part of the reason is that this user likes long answers, and many hit our
600-token limit.

### A mistake in our filter, found before building it

A conversation can contain a real preference *and* a one-off. The plan scored each conversation by its **best**
part. The work email that caused the trouble also shows a real preference (detailed), so it would have gotten full
marks, even with a perfect grader. The proposed fix is to score by the **worst** part instead.

**Where we are now:** we know the bar. On day 10, every realistic method ends at about 0.73, and a perfect one-off
filter reaches 0.85. The adapter has to get there without any history in the prompt.

---

## Step 8: Training the adapter (M4)

**What it is.** The core of the project. The adapter is a small set of extra numbers (about 33 million) on top of
Qwen's 4 billion. Every night, we change only those numbers, so that Qwen *without* any history answers like
Qwen *with* the history.

### One night, step by step

1. **Pick 80 requests.**

| Share | What | Why |
|---|---|---|
| 50% new | Requests about today's situations, including today's own | Learn what happened today |
| 30% replay | Requests about situations from earlier days | Don't forget them |
| 20% anchor | Things like "Convert 5 miles to kilometres" | Leave Qwen's normal behavior alone |

2. **The teacher answers.** The teacher is plain Qwen with the user's past conversations from the same situation in
   its prompt. For anchors, it sees no history.
3. **The adapter practices.** It sees only the request and learns to give the teacher's answer: 100 small steps, 8
   answers at a time.
4. **Tomorrow continues with the same adapter.** After 10 nights, it has practiced on 800 answers.

On days 4, 7 and 10, we test it on the same 66 questions as the baselines, with nothing about the user in the prompt.
This first version (`ours_all`) learns from every conversation, one-offs included. The filter comes in M5.

### What we changed from the plan

- **The teacher writes up to 600 tokens, not 300.** After 300, the code has started in only 62% of the coding
  answers, so the adapter would often never see which language to use. After 600, it's 95%.
- **The teacher only sees conversations from the same situation.** The plan also mixed in some from others, but the
  full history barely helped Qwen in our tests.
- **A cut-off answer isn't marked as finished.** Otherwise, the adapter would learn to stop in the middle.

### How we know the code works

We trained a tiny stand-in model with the real code:
- The adapter learns, while plain Qwen and its answers stay exactly the same.
- A run that we stopped on night 9 and restarted gave the same 198 answers as a run without a stop.
- The adapter's prompt never contains history, the teacher never sees the future, and training never touches the
  answer key or a test question.

It hasn't run on the real Qwen3-4B yet. That's what Colab is for.

### How we'll read the result

These bars were set before the first run:

| Check on day 10 | Needed |
|---|---|
| Adapter against no memory | +0.15 or more |
| Change in answer quality (1 to 5) | -0.30 or better |
| Largest drop of one preference since its best day | 0.25 or less |

The language preference is left out of the last check, because it's supposed to change on day 6.

**Don't be surprised by a narrow miss.** The teacher itself only reaches +0.15 on day 10, and it loses 0.39 in
quality. So we also compare the adapter with its teacher:
- **Close to the teacher:** training works, and the teacher is what we need to improve (M5).
- **Far below the teacher:** the training needs work, for example more steps.

### The first run (Dec 23, `dev0`)

| Check on day 10 | Needed | Result |
|---|---|---|
| Adapter against no memory | +0.15 or more | **+0.23**. Pass |
| Change in answer quality | -0.30 or better | **-0.50**. Fail |
| Largest drop of one preference | 0.25 or less | **0.50** (example first or explanation first). Fail |

**The good news: it learns, with nothing in the prompt.**

| | Day 4 | Day 7 | Day 10 | Tokens per prompt |
|---|---|---|---|---|
| No memory | 0.58 | 0.58 | 0.58 | 0 |
| Text profile (our rival) | 0.68 | 0.74 | 0.73 | 244 |
| Same-situation history (our teacher) | 0.94 | 0.75 | 0.73 | 4,054 |
| **Our adapter** | **0.92** | **0.80** | **0.81** | **0** |

It's ahead of the text profile on every test day, but only clearly on day 4. It also handled the switch from Rust to
JavaScript better than its teacher: 9 of 16 answers against 2 on day 7.

**Why one preference collapsed: a one-off.** On day 10, the user said "**Just this once**, could you talk me through
the idea first". That night, the adapter learned it as a habit. All 12 coding answers then explained first, many
starting with "Let's walk through the *idea* first". The trouble began on day 7, with an earlier one-off of the same
kind. When the user wanted something explained, not coded, the preference stayed at 0.88. Work emails show the same
problem: 4 of 12 became casual after the one-off on day 10. The filter (M5) is meant to stop this.

**Why quality dropped: mostly long coding answers.** All 22 of the adapter's coding answers hit our 600-token limit
and stop in the middle, many before the code is finished. There, quality falls by 1.14. In all other situations, it
falls by 0.18. This user likes detailed answers, so learning that preference gets punished by our limit.
(**Correction, Dec 24:** cut-offs explain only a small part. With a rating that ignores them, quality still falls by
0.42. See step 9.)

**We trained too hard.** Each night ends with a loss of 0.01, which means the adapter knows its 80 answers by heart.
But at the start of each night, the new answers surprise it *more* than on day 1 (0.56, then 0.92 on day 10). Fewer
steps might work better and would be faster.

**Where we are now:** the main idea works on one practice user. The two failures have likely causes, and step 9
works on both.

---

## Step 9: The one-off filter (M5)

**What it is.** A way to tell habits from one-time requests, *before* the adapter learns them. It works without the
answer key, just like a real assistant would have to.

### How it works, every night

1. **Find patterns.** Claude reads the day's six conversations and lists what the user asked to have changed. It keeps
   a running list, for example "wants code in Rust, seen 3 times". We don't tell it which kinds of preferences exist.
2. **Grade them.** For each pattern seen that day, Claude gets the user's words, how often and when they came up, and
   whether the user also asked for the opposite. It gives a score from 0 (one-time request) to 1 (lasting habit). When
   the opposite of an older pattern shows up, the older one is graded again, because the user may have changed their mind.
3. **Turn scores into weights.** A pattern's weight is its score, times how often it was seen (full weight from 3 times
   on). A conversation gets the weight of its **worst** pattern.
4. **Train as before.** The weight is the chance that the teacher sees that conversation. At 0.1, it's in 1 of 10
   prompts.

| Conversation | Its patterns | Weight |
|---|---|---|
| "Can you do this in Rust?" (third time) | Rust: score 0.9, seen 3 times | 0.9 |
| "Just this once, explain the idea first" | Explain first: score 0.1, seen once | 0.03 |
| "Give me more, and make it relaxed" (a work email) | More detail: 0.9. Relaxed email: 0.1, seen once | 0.03 |

The last row is why we changed the rule. By its best pattern, that email would have gotten 0.9.

### What we expect

This is a calculation, not a result. If Claude found every pattern perfectly, the teacher would see normal
conversations about 85% of the time and one-offs 3% to 12% of the time. With the plan's old rule, one-offs would be at
21% to 29% from day 7 on. Outdated conversations, like the old Rust ones, would fade to about 10%.

### Two more changes

- **A second quality rating.** Our first rating punishes answers for being cut off at our own limit. The new one ignores
  missing endings. Every method gets it, and Claude never knows which method it's rating. We added this *after* seeing
  the first adapter fail, so we always report both.
- **30 training steps instead of 100.** We test this on `dev0`. The rule, set in advance: we keep 30, unless the adapter
  follows over 0.05 fewer preferences.

**The hybrid comes along for free (M6).** The filtered adapter is also tested with today's conversations in its prompt.
It's the same adapter, so this only takes a few more test questions.

### The patterns Claude found (Dec 23, `dev0`, $0.35)

- **It found all 86 hints in the conversations and invented none.** They became 13 patterns.
- **The grader separated habits from one-offs perfectly:** the 6 current habits score 0.50 to 0.95, the 6 one-offs
  0.03 to 0.15.
- **It noticed the change of mind.** Rust fell from 0.83 on day 5 to 0.15 on day 7, while JavaScript rose from 0.25 on
  day 6 to 0.82 on day 9.
- **One-offs almost never reach the teacher:** their average weight is 0.05, against 0.80 for the rest. With the plan's
  old rule, it would be 0.24.

The weakest spot is formal work emails, at 0.50 on day 10. The user asked for a relaxed email that day, so Claude
wasn't sure if they were changing their mind. That's a fair doubt, so we left the grader's instructions alone.

This is one user, and we built these conversations so that every hint can be found. Real chats would be harder.

### The results (Dec 24, `dev0`)

30 training steps were enough: 0.77 on day 10, against 0.81 with 100, which is within the limit we set (0.05). So
everything below uses 30.

| Share of preferences followed | Day 4 | Day 7 | Day 10 | Tokens per prompt |
|---|---|---|---|---|
| Text profile (our rival) | 0.68 | 0.74 | 0.73 | 244 |
| Adapter without the filter | 0.89 | **0.85** | 0.77 | 0 |
| **Adapter with the filter** | **0.94** | 0.76 | **0.87** | 0 |
| True profile | 0.84 | 0.87 | 0.87 | 163 |

**1. On day 10, the filter clearly helps:** +0.10. All 12 work emails stay formal, while without it only 5 do. And the
adapter is now clearly ahead of the text profile (+0.13), with nothing in the prompt.

**2. On day 7, the filter hurts:** -0.09. The user had just switched to JavaScript. To the filter, a sudden change looks
like a one-off at first, so it waits for more proof: 7 of 16 answers used JavaScript, against 13 of 16 without the
filter. By day 10, both reach 13. **Resisting one-offs and noticing real changes pull in opposite directions.** Averaged
over the three test days, the two adapters are about equal.

**3. The hybrid repeats the lesson from v1.** It adds today's conversations to the prompt. On day 7, that helps (+0.10),
because it sees the switch to JavaScript right away. On day 10, today's only email conversation is the one-off "make it
sound relaxed". It lands in all 12 prompts, and 10 of 12 emails come out casual, although the adapter alone gets 12 of 12
right. What's in the prompt beats what's in the weights.

**4. Two checks still fail.**

| Check on day 10 | Needed | With the filter |
|---|---|---|
| Against no memory | +0.15 or more | **+0.29**. Pass |
| Quality, first rating | -0.30 or better | **-0.33**. Fail |
| Quality, ignoring cut-offs | -0.30 or better | **-0.39**. Fail |
| Largest drop of one preference | 0.25 or less | **0.35** (example first). Fail |

- *Quality:* I expected cut-off answers to explain most of the drop. They don't. But the training isn't the cause either:
  the teacher loses 0.41, and simply telling Qwen the true preferences costs 0.53. Following this user seems to cost Qwen
  some quality, whichever way it learns the preferences. Only the text profile loses less (0.21).
- *Example first:* it holds when the user wants something explained (0.88), but not in coding (0.25). Even a perfect
  one-off filter only gets the teacher to 0.50 there.

**Where we are now:** on one practice user, the adapter with the filter beats every method we could really use on
day 10. The three test users will show whether that holds.

---

## Step 10: The final runs (M7)

**What it is.** The same comparison, on three users we never used for tuning. Only these results count.

**Why three new users?** We made every choice while looking at `dev0`: the model, the filter rule, the 30 steps. So
`dev0` could look good partly because we fitted our choices to it.

### What we froze on Dec 24

- **All settings and all prompts.** An automatic test now fails if one of them changes.
- **Two failed checks, accepted as known limits:** quality drops by more than 0.3, and "example first" fell too far in
  coding. We report both checks for every test user too.
- **What counts as success.** We wrote this down *before* running a test user, so we can't bend it afterwards:

| Question | Compared on day 10 | Supported if |
|---|---|---|
| **H1:** does the adapter match a written profile, without using tokens? | Adapter with filter against text profile | The 95% interval is above -0.05 ("matches") or above 0 ("beats") |
| **H2:** does the filter stop one-offs, without losing real preferences? | Adapter with against without the filter | One-offs are applied less often (interval below 0), *and* standard questions stay above -0.05 |
| **H3:** does filtering by situation help? | Retrieval with against without the filter | The interval is above 0 |

Next to day 10, we always show the average of days 4, 7 and 10. On `dev0`, the filter looked good on day 10 but worse on
day 7, and leaving that out would be misleading.

### What the 95% interval does and doesn't say

It covers luck in *which questions* we asked, not in *which users* we picked. With three users, nobody can say how well
this works for people in general. So the report shows each user separately.

### What you'll get

`outputs/report.md` with all tables and four figures, plus `outputs/report_examples.md` with example answers.

### The results (Dec 24, three test users)

| Share of preferences followed | Day 4 | Day 7 | Day 10 | Tokens per prompt |
|---|---|---|---|---|
| No memory | 0.51 | 0.35 | 0.35 | 0 |
| Text profile (our rival) | 0.73 | 0.60 | 0.68 | 234 |
| Adapter without the filter | 0.75 | 0.61 | 0.77 | 0 |
| **Adapter with the filter** | 0.74 | 0.66 | 0.72 | 0 |
| True profile | 0.82 | 0.81 | 0.81 | 174 |

| Question | Difference on day 10 | Answer |
|---|---|---|
| **H1:** does the adapter match the text profile? | +0.04 (-0.02 to 0.10) | **Yes**, but it isn't shown to be better |
| **H2:** does the filter stop one-offs without losing real preferences? | One-offs +0.04, real preferences -0.02 | **No** |
| **H3:** does filtering by situation help retrieval? | +0.07 (0.02 to 0.11) | **Yes** |

**The core idea works.** With nothing in the prompt, the adapter keeps up with a profile that Claude rewrites every
night. It's especially good at tone, which depends on the situation: 0.86 against 0.64.

**The filter didn't help, although it found every one-off.** There was little to gain, because the adapter without the
filter rarely applied one-offs anyway (17%, against 13% with the true profile). And the filter also hid about a fifth of
the real conversations.

**What `dev0` taught us.** There, the filter looked clearly helpful on day 10 (+0.10). On three new users, that was gone.
Without separate test users, we would have reported something that isn't true.

The full conclusions, with limits and ideas for later, are in `outputs/conclusions.md`. The report with all tables and
figures is `outputs/report.md`.

**Where we are now:** the quick version of v2 is finished.

### For the full run later

1. **Train every adapter more than once,** so we know how much of a difference is just luck in training.
2. **Use more users.** Three can't tell us how well this works in general.
3. **Test the hybrid properly, with one-offs filtered from today's conversations too.** It looked good, but we hadn't
   planned that test.
4. **Make the filter react faster to real changes,** or drop it.

---

## Which file does what

| File | Job |
|---|---|
| `config.py` | Every setting and random seed |
| `catalog.py` | The possible preferences, what they look like, and the topics |
| `schemas.py` | The shape of a conversation, a profile and a test question |
| `data_gen.py` | Creates a synthetic user (step 3) |
| `llm_clients.py` | Talks to Claude and Qwen, trains adapters, and keeps the cache |
| `store.py` | Stores, tags and searches past conversations |
| `consolidation.py` | Picks each night's requests, asks the teacher, trains the adapter (step 8) |
| `conditions.py` | Decides what each condition puts in the prompt |
| `judge.py` | Grades answers |
| `eval_gen.py` | Writes the test questions and training prompts (step 5) |
| `validate_judge.py` | Tests whether the judge can be trusted (step 5) |
| `compare_models.py` | Tests which base model can follow preferences (step 5) |
| `label_page.py` | Builds the page where you label answers |
| `metrics.py` | Turns graded answers into scores |
| `patterns.py` | Finds the user's patterns and grades them (step 9) |
| `rate_quality.py` | Adds the second quality rating to older results |
| `run.py` | Runs everything in order |
| `text_profile.py` | Writes the nightly text profile (step 7) |
| `report.py` | Result tables for the notebook |
| `final_report.py` | Compares the methods across the test users and writes the report (step 10) |
| `stubs.py` | Canned text for free testing |
| `setup.sh` | One-time setup on your computer |
| `check_setup.py` | Checks the GPU, packages, API key and models |
| `colab.ipynb` | Runs the GPU steps in Colab |
| `benchmark.py`, `benchmark.ipynb` | Times each GPU type, so we can size the experiment |
| `tests/` | Automatic checks that the code does what this file says |
