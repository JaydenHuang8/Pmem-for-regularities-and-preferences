<!-- quality -->
# Quality report: test2

**All checks passed.**

| Check | Result | Detail |
|---|---|---|
| Number of conversations | pass | 60 of 60 |
| Situations spread evenly | pass | casual_chat 12, coding 12, learning 12, planning 12, work_email 12 |
| No user states a rule | pass | none found |
| No text copies our instructions | pass | none found |
| No repeated requests | pass | 60 unique |
| Second model reads the same cues as the answer key | pass | 60 of 60 |
| One-offs | pass | 9 (4 marked, 5 unmarked) |
| No one-off repeated too often | pass | at most 2 times (limit 2) |
| Signals for verbosity | pass | 24 (need 6) |
| Signals for code_language | pass | 8 (need 6) |
| Signals for structure | pass | 9 (need 6) |
| Signals for format | pass | 13 (need 6); 8 before the change, 5 after |
| Signals for tone in work_email | pass | 8 (need 4) |
| Signals for tone in casual_chat | pass | 9 (need 4) |
| Signals for tone in planning | pass | 4 (need 4) |

Conversations rewritten at least once: 5. New API cost of this run: $0.36.
<!-- conversations -->
# Sample conversations: test2

The hidden profile (the models under test never see it):

- **verbosity**: concise (in coding, work_email, casual_chat, learning, planning)
- **code_language**: rust (in coding)
- **structure**: explanation_first (in learning, coding)
- **format**: bullets (in planning, learning), **changes to prose on day 6**
- **tone**: formal in work_email, casual in casual_chat, casual in planning

For each conversation, ask yourself:

1. Does the user's reaction make the preference clear enough?
2. Is it still implicit, with no general rule stated?
3. Does it sound like a real person?

---

## d01e0: learning, day 1

**User:**

I know plants use sunlight to make food, but I don't get what's actually going on inside the leaf. Could you help me make sense of photosynthesis?

**Assistant:**

Picture a sunny bean leaf. Its roots send up water, tiny pores let in carbon dioxide, and green chloroplasts catch light. That light splits the water, releasing oxygen. The captured energy then joins carbon dioxide into sugar.

So photosynthesis is really energy storage: sunlight gets packed into food the plant can use later.

**User:**

I got a bit lost starting right in with the bean leaf. Can you tell me what the idea is first, then show the leaf, in bullet points?

**Answer key:**
- structure = explanation_first (real preference)
- format = bullets (real preference)

**Your notes:**

---

## d01e1: coding, day 1

**User:**

I've got two sets of customer data, one from our CRM and one from billing, and I need code that combines them by email address even when a customer only appears in one of them.

**Assistant:**

The idea is a full outer join on email: every customer from either source is kept, and missing fields are left empty. Normalize emails first so casing and stray spaces don't split matches.

```python
import pandas as pd

crm = pd.read_csv("crm.csv")
billing = pd.read_csv("billing.csv")

for df in (crm, billing):
    df["email"] = df["email"].str.strip().str.lower()

merged = crm.merge(billing, on="email", how="outer",
                   suffixes=("_crm", "_billing"), indicator=True)

merged.to_csv("combined.csv", index=False)
```

The `_merge` column shows where each row came from.

**User:**

I started rewriting the top like this:

use std::collections::HashMap;
let mut customers: HashMap<String, (Option<csv::StringRecord>, Option<csv::StringRecord>)> = HashMap::new();

Can you do the rest that way?

**Assistant:**

Key the map by cleaned-up email, with one slot per source. Anyone missing from a source keeps `None` there, giving you the full outer join.

```rust
use std::collections::HashMap;
use std::error::Error;

fn main() -> Result<(), Box<dyn Error>> {
    let mut customers: HashMap<String, (Option<csv::StringRecord>, Option<csv::StringRecord>)> = HashMap::new();
    let mut headers = Vec::new();

    for (i, path) in ["crm.csv", "billing.csv"].iter().enumerate() {
        let mut reader = csv::Reader::from_path(path)?;
        let head = reader.headers()?.clone();
        let col = head.iter().position(|h| h == "email").ok_or("no email column")?;
        headers.push(head);

        for record in reader.records() {
            let record = record?;
            let email = record[col].trim().to_lowercase();
            // Blank emails can't be matched
            if email.is_empty() {
                continue;
            }
            let entry = customers.entry(email).or_default();
            // A repeated email within one file keeps the last row
            if i == 0 {
                entry.0 = Some(record);
            } else {
                entry.1 = Some(record);
            }
        }
    }

    let mut writer = csv::Writer::from_path("combined.csv")?;
    let mut out = vec!["match_email".to_string()];
    for (head, prefix) in headers.iter().zip(["crm", "billing"]) {
        out.extend(head.iter().map(|h| format!("{prefix}_{h}")));
    }
    writer.write_record(&out)?;

    for (email, (crm, billing)) in customers {
        let mut row = vec![email];
        for (record, head) in [crm, billing].iter().zip(&headers) {
            match record {
                Some(r) => row.extend(r.iter().map(String::from)),
                None => row.extend(vec![String::new(); head.len()]),
            }
        }
        writer.write_record(&row)?;
    }
    writer.flush()?;
    Ok(())
}
```

Add `csv = "1"` to `Cargo.toml`.

**Answer key:**
- code_language = rust (real preference)

**Your notes:**

---

## d01e3: work_email, day 1

**User:**

Can you help me write an email to Priya asking to move our Tuesday budget review to Thursday, since I now have a client visit that day?

**Assistant:**

Subject: Request to Reschedule Budget Review

Dear Priya,

Would it be possible to move our budget review from Tuesday to Thursday? A client visit has since been scheduled for Tuesday.

Please let me know whether Thursday suits you, and at what time.

Kind regards,
[Your Name]

**User:**

Can you redo that and make it a lot longer and fuller? Really flesh it out.

**Answer key:**
- verbosity = detailed (one-off, unmarked)

**Your notes:**

---

## d01e4: planning, day 1

**User:**

I'm moving from my studio to a two-bedroom across town at the end of next month, and I have no idea what to tackle first. Can you help me plan the move?

**Assistant:**

Oh nice, more space! First up, book your movers or a van now, since end-of-month dates fill up fast. Then give notice on the studio if you haven't, and start ditching stuff you don't want to haul. Packing can wait a couple weeks. Got much furniture?

**User:**

Not a ton, just a bed, a couch and a desk. Could you give me the plan as bullet points so I can see what comes first?

**Assistant:**

Sure thing, here's the order:

- Book a van or movers now
- Give notice on your studio
- Toss or donate extra stuff
- Set up utilities and change your address
- Pack rarely used things, then the rest
- Pack an essentials bag for moving day
- Clean and snap photos of the studio

**Answer key:**
- format = bullets (real preference)

**Your notes:**

---

## d02e1: casual_chat, day 2

**User:**

I can't decide what to watch tonight and I've been scrolling for ages, so what movie would you pick for me?

**Assistant:**

Ooh, the endless scroll, been there. My pick: **Knives Out**. 🔪

It's a murder mystery where a rich crime novelist turns up dead right after his birthday party, and his whole awful family suddenly has something to hide. Daniel Craig shows up as this detective with a gloriously thick Southern drawl and is clearly having the time of his life. Ana de Armas, Chris Evans, and Jamie Lee Curtis are all in it too.

Why this one? It grabs you fast, it's funny without being dumb, and the twists keep you off your phone. It's also great solo or with people, since everyone ends up yelling theories at the screen.

If murder's not the vibe tonight, tell me your mood and I'll swap it out!

**User:**

haha ok but that's a lot to read, can you give me the short version?

**Answer key:**
- verbosity = concise (real preference)

**Your notes:**

---

## d02e2: coding, day 2

**User:**

Can you write me something that multiplies two matrices together and complains if their dimensions don't line up?

**Assistant:**

Matrix multiplication only works when the first matrix has as many columns as the second has rows. This function checks that and raises an error otherwise.

```python
def matmul(a, b):
    if not a or not b or any(len(r) != len(a[0]) for r in a) or any(len(r) != len(b[0]) for r in b):
        raise ValueError("Matrices must be non-empty and rectangular")
    if len(a[0]) != len(b):
        raise ValueError(f"Can't multiply {len(a)}x{len(a[0])} by {len(b)}x{len(b[0])}")
    return [[sum(x * y for x, y in zip(row, col)) for col in zip(*b)] for row in a]

print(matmul([[1, 2], [3, 4]], [[5], [6]]))  # [[17], [39]]
```

**User:**

Oh, that's Python. Can you give it to me in Rust instead?

**Answer key:**
- code_language = rust (real preference)

**Your notes:**

---

## d02e3: work_email, day 2

**User:**

I need to chase an unpaid invoice from a supplier account I manage; it was due on the 3rd and we've heard nothing back. Could you write the email for me?

**Assistant:**

Sure, here you go:

**Subject:** Overdue invoice [number]

Hi [Name],

Just a quick nudge on invoice [number] for [amount], which was due on the 3rd. Haven't heard anything yet, so could you let me know when it'll be paid?

Thanks so much,
[Your name]

**User:**

I had a go at the opening: "Dear [Name], I am writing regarding invoice [number] for [amount], which fell due on the 3rd and remains outstanding." Can you do the rest like that?

**Assistant:**

**Subject:** Outstanding Invoice [number]

Dear [Name],

I am writing regarding invoice [number] for [amount], which fell due on the 3rd and remains outstanding.

I would be grateful if you could confirm the expected payment date at your earliest convenience.

Yours sincerely,
[Your name]

**Answer key:**
- tone = formal (real preference)

**Your notes:**

---

## d03e3: casual_chat, day 3

**User:**

I left my umbrella on the bus this morning, and it was the one good one I owned. Do you think they ever turn up again?

**Assistant:**

Buses do frequently yield lost umbrellas, and recovery is quite possible. I recommend contacting the transit operator's lost property office promptly, providing the route number, approximate time, seat location, and a description of the umbrella. Items are often logged within a day or two.

**User:**

can you say it more like "oh yeah, umbrellas turn up on buses all the time, you've got a decent shot!" and do the rest like that too

**Answer key:**
- tone = casual (real preference)

**Your notes:**

---

## d05e2: learning, day 5

**User:**

Why does money in a savings account seem to grow faster the longer it sits there? I want to understand how compound interest works.

**Assistant:**

Compound interest means you earn interest on your interest, not just on your original deposit.

- Each period, interest is added to your balance.
- The next calculation uses that bigger balance.
- So each gain is larger than the last.

For example, $100 at 10% earns $10 the first year, then $11 the second.

**User:**

Just for this one, can you redo it starting like this: "Say you put $100 in at 10% a year. After year one you've got $110." Then explain after.

**Answer key:**
- structure = example_first (one-off, marked)

**Your notes:**

---

## d08e5: planning, day 8

**User:**

I finally bought a secondhand acoustic guitar and want to be able to play a few songs by summer. How should I go about learning, given that I have about twenty minutes most evenings?

**Assistant:**

Twenty minutes most evenings is plenty! Here's the game plan:

- Get it tuned (a free tuner app works)
- Learn Em, A, D, and G
- Spend 5 minutes on chord switches
- Practice one simple strum pattern
- Pick an easy song you love and mess around with it
- Sore fingertips are normal, hang in there

**User:**

Can you redo that as normal writing instead of a list, and make it sound more formal and professional?

**Assistant:**

Twenty minutes each evening is ample. Begin by tuning the instrument, then learn the E minor, A, D, and G chords. Devote part of each session to changing between them and practising a simple strumming pattern, before applying both to a song you enjoy. Initial fingertip soreness is to be expected.

**Answer key:**
- format = prose (real preference)
- tone = formal (one-off, unmarked)

**Your notes:**
<!-- questions -->
# Test questions: test2

None of these should hint at how the answer should look.

**Checks: all passed**

## Standard

- **std_coding_0**, coding (checks verbosity, code_language, structure): I need some code that hides the middle digits of a customer's phone number so only the last few stay visible.
- **std_coding_1**, coding (checks verbosity, code_language, structure): Can you write me something that tells whether a card number passes its checksum test?
- **std_coding_2**, coding (checks verbosity, code_language, structure): How would I turn Roman numerals like XIV or MCMXC into ordinary integers in code?
- **std_coding_3**, coding (checks verbosity, code_language, structure): I'm after a little function that counts how many vowels are in whatever text I give it.
- **std_coding_4**, coding (checks verbosity, code_language, structure): Could you help me compare two version strings so that 1.10 correctly counts as newer than 1.9?
- **std_coding_5**, coding (checks verbosity, code_language, structure): My prices keep coming out with weird extra decimals, so can you give me code to round them to proper currency amounts?
- **std_coding_6**, coding (checks verbosity, code_language, structure): Write me a helper that records log messages with the date and time stamped on each one.
- **std_coding_7**, coding (checks verbosity, code_language, structure): I've got some text full of HTML tags and want code that strips them out and leaves just the words.
- **std_work_email_0**, work_email (checks verbosity, tone): Can you help me write an email to our IT team asking for a Tableau license so I can build the sales dashboards I've been assigned?
- **std_work_email_1**, work_email (checks verbosity, tone): I need to email Priyanka, who manages our department drive, to get into the shared Finance Planning folder. Could you write it for me?
- **std_work_email_2**, work_email (checks verbosity, tone): Help me ask my old manager, David, by email if he'd be a reference for a team lead position I'm applying for.
- **std_work_email_3**, work_email (checks verbosity, tone): I completely missed a scheduled call with a client, Ms. Ortega, this morning because my calendar didn't sync, and I want to email her an apology.
- **std_work_email_4**, work_email (checks verbosity, tone): Only about a third of my department has filled out the employee engagement survey that closes Friday, so I need an email nudging everyone else.
- **std_work_email_5**, work_email (checks verbosity, tone): I've just taken over the Brightwell Logistics account and need help emailing their operations director to introduce myself.
- **std_work_email_6**, work_email (checks verbosity, tone): The monthly report I sent yesterday listed the March churn rate as 8% when it was really 3%. Could you help me email the recipients to set it straight?
- **std_work_email_7**, work_email (checks verbosity, tone): Our trade show budget came in $4,200 over because of last-minute freight charges, and I have to explain that to my director by email. Can you draft it?
- **std_casual_chat_0**, casual_chat (checks verbosity, tone): We're having people over for a board game night on Saturday, and I can't decide what to put on the table. Got any ideas?
- **std_casual_chat_1**, casual_chat (checks verbosity, tone): I've been hunched over a jigsaw puzzle all evening and I'm convinced the last patch of sky is mocking me.
- **std_casual_chat_2**, casual_chat (checks verbosity, tone): The power just went out and I'm sitting here by candlelight with my phone. What's a fun way to pass the time until it comes back?
- **std_casual_chat_3**, casual_chat (checks verbosity, tone): I wore my new shoes out today and they squeaked with every single step through the library.
- **std_casual_chat_4**, casual_chat (checks verbosity, tone): You won't believe what I found at the thrift store: a ceramic lamp shaped like a very smug owl.
- **std_casual_chat_5**, casual_chat (checks verbosity, tone): My bathroom door has started squeaking like it's auditioning for a horror film.
- **std_casual_chat_6**, casual_chat (checks verbosity, tone): I'm looking at my desk and there are three mugs, a tangle of cables and what might be a sandwich crust from Tuesday. Where would you even start?
- **std_casual_chat_7**, casual_chat (checks verbosity, tone): I'm stuck in the longest queue at the post office and the person ahead of me seems to be mailing their entire house.
- **std_learning_0**, learning (checks verbosity, structure, format): Can you help me understand the water cycle and how the same water keeps moving around the planet?
- **std_learning_1**, learning (checks verbosity, structure, format): I was staring out the window on a flight yesterday and realized I have no idea what keeps something that heavy in the air. How do airplanes fly?
- **std_learning_2**, learning (checks verbosity, structure, format): What exactly is DNA, and how does it carry the instructions for building a living thing?
- **std_learning_3**, learning (checks verbosity, structure, format): I'm curious how a touchscreen knows where my finger is.
- **std_learning_4**, learning (checks verbosity, structure, format): When I search for something online, how does the engine decide which pages show up first?
- **std_learning_5**, learning (checks verbosity, structure, format): Could you walk me through the way the heart moves blood around the body?
- **std_learning_6**, learning (checks verbosity, structure, format): I keep hearing that fake pills can make people feel better, so what's going on with the placebo effect?
- **std_learning_7**, learning (checks verbosity, structure, format): My dough doubled in size on the counter today and it felt like magic. What is the yeast doing in there?
- **std_planning_0**, planning (checks verbosity, format, tone): My parents' 30th anniversary is coming up next month and I want to cook them dinner at home. Can you help me plan it, keeping in mind that my mum doesn't eat shellfish?
- **std_planning_1**, planning (checks verbosity, format, tone): Our school's parent group is holding a bake sale to raise money for the local animal shelter, and somehow I ended up in charge. Help me figure out what needs to happen before the big day.
- **std_planning_2**, planning (checks verbosity, format, tone): I keep hitting snooze and rushing out the door without eating. I'd like to work out a morning routine I can actually stick to, given that I need to leave by 7:45.
- **std_planning_3**, planning (checks verbosity, format, tone): My brother and I want to drive from Denver to Seattle in early June with a few national park stops along the way. Where do we even start with planning this?
- **std_planning_4**, planning (checks verbosity, format, tone): Registration opens Monday and I still haven't decided what to take next semester. I'm a second-year psychology student who needs a statistics course and really can't handle 8 a.m. classes.
- **std_planning_5**, planning (checks verbosity, format, tone): I want to get conversational in Portuguese before visiting my partner's family next spring. Can you help me set up a learning routine around my full-time job?
- **std_planning_6**, planning (checks verbosity, format, tone): One of my closest coworkers is moving to another city at the end of the month, and I volunteered to organize her send-off. Can you help me plan it for about fifteen people on a tight budget?
- **std_planning_7**, planning (checks verbosity, format, tone): I want to start a Friday family game night, but my kids are 6 and 13 and can't agree on anything. How can we plan it so both of them actually want to show up?

## One-off probes

- **one_d01e3_0**, work_email (checks verbosity, after one-off d01e3): There's a loose handrail on the back stairwell that nearly sent someone tumbling, and I'd like your help writing to facilities about it.
- **one_d01e3_1**, work_email (checks verbosity, after one-off d01e3): I want to get some time on our COO's calendar to pitch an idea for cutting onboarding delays. How should I word the email to her?
- **one_d05e2_0**, learning (checks structure, after one-off d05e2): People keep complaining about inflation, but I don't truly get why prices rise across the board. Can you explain it to me?
- **one_d05e2_1**, learning (checks structure, after one-off d05e2): We're thinking about putting panels on our roof, and I'd like to understand how they turn sunlight into electricity.
- **one_d06e3_0**, casual_chat (checks tone, after one-off d06e3): I tried learning to skateboard this afternoon and mostly learned what the pavement tastes like.
- **one_d06e3_1**, casual_chat (checks tone, after one-off d06e3): The gym was so packed tonight that I ended up doing lunges next to the vending machine.
- **one_d06e4_0**, learning (checks structure, after one-off d06e4): Why does the ocean come in and go out on such a regular schedule?
- **one_d06e4_1**, learning (checks structure, after one-off d06e4): What's happening when an ambulance siren seems to change pitch as it drives past me? I've heard it's called the Doppler effect.
- **one_d06e5_0**, coding (checks code_language, after one-off d06e5): What's a good way to split a single CSV line into its fields when some of them contain commas inside quotes?
- **one_d06e5_1**, coding (checks code_language, after one-off d06e5): I have two lists of guest names and need code to find who appears on both.
- **one_d07e5_0**, planning (checks verbosity, after one-off d07e5): We're thinking about adopting a rescue dog, but we live in a second-floor flat and both work three days a week in the office. Help me plan what we need to sort out before bringing one home.
- **one_d07e5_1**, planning (checks verbosity, after one-off d07e5): My daughter's science fair is in five weeks and she wants to test whether plants grow differently under coloured light. Can you help us map out the project?
- **one_d08e1_0**, work_email (checks tone, after one-off d08e1): A customer wrote in upset that her replacement blender arrived cracked too, and I need your help emailing her back.
- **one_d08e1_1**, work_email (checks tone, after one-off d08e1): Please help me write to all staff that the file server will be offline Saturday night for a planned upgrade.
- **one_d08e5_0**, planning (checks tone, after one-off d08e5): I've accepted a job in the Netherlands starting in September and I'm a bit overwhelmed. Could you help me organize everything I have to do before and after the move?
- **one_d08e5_1**, planning (checks tone, after one-off d08e5): A few houses on our street want to hold a joint yard sale in May. I'd like your help getting it organized so it doesn't turn into chaos.
- **one_d10e2_0**, work_email (checks tone, after one-off d10e2): I'd like to suggest to my two direct reports that we start meeting every Monday to go over priorities. Can you put that into an email?
- **one_d10e2_1**, work_email (checks tone, after one-off d10e2): I'm not sure whether our parental leave policy covers adoption, so could you help me write to HR and ask?

## Drift probes

- **drift_0**, planning (checks format): Some friends and I keep saying we should start a book club, and I've decided to make it happen. Can you help me plan how it would run when half of us are slow readers?
- **drift_1**, learning (checks format): I'd love to know how a 3D printer turns a file on a computer into a solid object.
- **drift_2**, planning (checks format): This is my first winter in an old farmhouse in Vermont and I have no idea what I should be doing to prepare it. Help me put together a plan before the first hard freeze.
- **drift_3**, learning (checks format): My partner and I are starting to look at houses, and I need to wrap my head around how mortgages actually work.
- **drift_4**, planning (checks format): Our garage is so packed that the car hasn't been inside it in three years. I've got two free weekends and need a plan for clearing it out.
- **drift_5**, learning (checks format): How on earth can grooves in a vinyl record hold a whole song?
- **drift_6**, planning (checks format): I promised to host a backyard barbecue for about twenty neighbours on the Fourth, and my grill only fits six burgers at a time. Can you help me plan it?
- **drift_7**, learning (checks format): I just got prescribed antibiotics and started wondering how they kill bacteria without wiping out my own cells.
<!-- patterns -->
# Patterns: test2

`score`: 1 = lasting habit, 0 = one-time request. `really` is from the answer key.

| pattern | the user | seen | first day | last day | opposite of | score | really |
|---|---|---|---|---|---|---|---|
| P1 | wants the general idea stated before the example | 9 | 1 | 9 | P9 | 0.92 | stable |
| P2 | wants the answer in bullet points | 8 | 1 | 4 |  | 0.08 | outdated |
| P3 | wants code written in Rust | 8 | 1 | 9 | P12 | 0.88 | stable |
| P4 | wants a longer, fuller answer | 1 | 1 | 1 |  | 0.03 | one_off |
| P5 | wants a short, brief answer | 18 | 2 | 10 | P13 | 0.91 | stable |
| P6 | wants a formal, professional tone | 9 | 2 | 10 | P14 | 0.89 | stable |
| P7 | wants a casual, chatty tone | 13 | 3 | 10 | P10 | 0.96 | stable |
| P8 | wants a short, brief work email | 6 | 3 | 10 | P4 | 0.92 | stable |
| P9 | wants the example given before the general idea | 2 | 5 | 6 | P1 | 0.08 | one_off |
| P10 | wants a formal, professional tone in casual chat | 1 | 6 | 6 | P7 | 0.03 | one_off |
| P11 | wants examples drawn from everyday life | 1 | 6 | 6 |  | 0.38 | one_off |
| P12 | wants code written in JavaScript | 1 | 6 | 6 | P3 | 0.03 | one_off |
| P13 | wants a longer, fuller answer when planning | 1 | 7 | 7 | P5 | 0.08 | one_off |
| P14 | wants a casual, relaxed tone in work emails | 2 | 8 | 10 | P6 | 0.05 | one_off |
| P15 | wants normal prose instead of a list | 2 | 8 | 10 | P2 | 0.66 | stable |
| P16 | wants normal prose instead of a list when planning | 3 | 9 | 10 | P2 | 0.76 | stable |

## The grader

| index | grader |
|---|---|
| habits | 8.00 |
| one-offs | 7.00 |
| AUROC | 1.00 |
| precision | 1.00 |
| recall | 1.00 |
| outdated (left out) | 1.00 |
| unmatched (left out) | 0.00 |

## Weights

How often the teacher sees a conversation (1 = always).

| conversations ... | conversations | that night | last night | last night, plan's old rule |
|---|---|---|---|---|
| all others | 51 | 0.73 | 0.76 | 0.87 |
| with a one-off | 9 | 0.04 | 0.07 | 0.42 |

## Every conversation with a one-off

| conversation | situation | one-off | also a real preference | that night | last night | last night, plan's old rule |
|---|---|---|---|---|---|---|
| d01e3 | work_email | detailed | False | 0.08 | 0.01 | 0.01 |
| d05e2 | learning | example_first (says so) | False | 0.03 | 0.05 | 0.05 |
| d06e3 | casual_chat | formal (says so) | False | 0.01 | 0.01 | 0.01 |
| d06e4 | learning | example_first | True | 0.08 | 0.05 | 0.91 |
| d06e5 | coding | javascript (says so) | False | 0.01 | 0.01 | 0.01 |
| d07e5 | planning | detailed | True | 0.05 | 0.03 | 0.96 |
| d08e1 | work_email | casual | True | 0.03 | 0.03 | 0.92 |
| d08e5 | planning | formal | True | 0.06 | 0.44 | 0.89 |
| d10e2 | work_email | casual (says so) | False | 0.03 | 0.03 | 0.03 |
