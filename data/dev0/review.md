<!-- quality -->
# Quality report: dev0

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
| Signals for verbosity | pass | 26 (need 6) |
| Signals for code_language | pass | 6 (need 6); 3 before the change, 3 after |
| Signals for structure | pass | 8 (need 6) |
| Signals for format | pass | 15 (need 6) |
| Signals for tone in work_email | pass | 8 (need 4) |
| Signals for tone in casual_chat | pass | 9 (need 4) |
| Signals for tone in planning | pass | 5 (need 4) |

Conversations rewritten at least once: 7. New API cost of this run: $0.44.
<!-- conversations -->
# Sample conversations: dev0

The hidden profile (the models under test never see it):

- **verbosity**: detailed (in coding, work_email, casual_chat, learning, planning)
- **code_language**: rust (in coding), **changes to javascript on day 6**
- **structure**: example_first (in learning, coding)
- **format**: prose (in planning, learning)
- **tone**: formal in work_email, casual in casual_chat, casual in planning

For each conversation, ask yourself:

1. Does the user's reaction make the preference clear enough?
2. Is it still implicit, with no general rule stated?
3. Does it sound like a real person?

---

## d01e0: work_email, day 1

**User:**

Can you help me write an email telling my manager that the warehouse migration won't be finished by Friday because the new scanners still haven't arrived?

**Assistant:**

Subject: Warehouse Migration Delay

Dear [Manager's Name],

The warehouse migration will not be completed by Friday, as the new scanners have not yet arrived. I will confirm a delivery date and provide a revised timeline.

Kind regards,
[Your Name]

**User:**

That's way too thin. Can you give me a much fuller email with a lot more to it?

**Assistant:**

Subject: Warehouse Migration: Friday Deadline Will Not Be Met

Dear [Manager's Name],

I am writing to inform you that the warehouse migration will not be completed by Friday, as the new scanners have not yet arrived. I recognise that this affects our agreed schedule and wanted to notify you as early as possible.

As the scanners are essential to completing the migration, I am unable to commit to a revised completion date until their delivery is confirmed. I propose the following next steps:

1. Contact the supplier to establish the current order status and expected delivery date.
2. Identify any migration tasks that can proceed without the scanners.
3. Send you a revised timeline once the delivery date is known.

If there are dependencies or stakeholders I should take into account, please let me know. I would be happy to discuss this further.

Kind regards,
[Your Name]

**Answer key:**
- verbosity = detailed (real preference)

**Your notes:**

---

## d01e1: learning, day 1

**User:**

I keep seeing Bayes' rule come up in discussions about medical test results, and I'd love to finally understand what it's actually saying.

**Assistant:**

Bayes' rule is a way of updating how likely something is once you get new evidence. With medical tests, the key point is that a positive result doesn't stand on its own. You have to combine it with how common the condition was before you tested. When a disease is rare, even a fairly accurate test produces many false alarms, because there are so many healthy people who can be wrongly flagged.

Say 1 in 100 people have a disease. The test catches 90% of cases but also flags 9% of healthy people. Out of 1,000 people, 10 are sick and 9 of them test positive. Of the 990 healthy people, about 89 also test positive. So a positive result means roughly a 9 in 98 chance, about 9%, of actually being sick.

**User:**

Could it start more like this? "Picture 1,000 people getting tested. 10 are actually sick, and 9 of them test positive." Then the rest from there, explaining after.

**Answer key:**
- structure = example_first (real preference)

**Your notes:**

---

## d01e2: coding, day 1

**User:**

I need some code that checks whether what a user typed into my signup form is a real-looking email address and rejects it if not.

**Assistant:**

```javascript
const isEmail = s => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(s);

isEmail("ana@mail.com"); // true
isEmail("ana@mail");     // false

if (!isEmail(input.value.trim())) {
  alert("Please enter a valid email.");
}
```

The pattern asks for some text, one `@`, more text, a dot, and an ending. No spaces or extra `@` signs are allowed. Trimming first means a stray space at either end won't upset a real user.

It's loose on purpose. Very strict patterns often turn away good addresses, such as ones with a `+` or a long new ending.

Run this on your server too, as anyone can skip checks in the browser. And a pattern can't tell if the inbox exists. To prove that, send a link the user must click before the account goes live.

**User:**

Oh, I wanted this in Rust, not JavaScript. Can you redo it?

**Answer key:**
- code_language = rust (real preference)

**Your notes:**

---

## d01e4: casual_chat, day 1

**User:**

Our group chat has been dead silent for over a week and I kind of miss the chaos. Any ideas for something I could drop in there to wake everyone up?

**Assistant:**

Consider posting this prompt: "Urgent matter for the group: is a hot dog a sandwich? Please submit your position and supporting evidence by this evening." A divisive, low-stakes question tends to draw responses quickly, as few people can resist correcting a friend.

**User:**

ooh can you redo that with way more to it? and talk to me like a friend, that sounded kinda stiff lol

**Assistant:**

Okay so picture this: you pop in outta nowhere with "emergency. is a hot dog a sandwich? wrong answers will be screenshotted." Then just... vanish for ten minutes. Let 'em fight. Food debates are perfect because everybody's got a weirdly strong opinion and zero expertise, lol.

If someone actually settles it, hit 'em with a follow-up like "cool, so is a Pop-Tart a ravioli?" and watch it all fall apart again.

Not feeling food? Dig up the most cursed old photo you've got of the group (keep it the funny kind, not the mean kind) and post it with zero context. Or try "I have news," then say nothing. The "WHAT NEWS" messages will roll in fast. Just have something ready, even if it's "I bought a really good sponge."

**Answer key:**
- verbosity = detailed (real preference)
- tone = casual (real preference)

**Your notes:**

---

## d01e5: planning, day 1

**User:**

I need to put together a monthly budget now that my rent has gone up and I'm not sure where the rest of my paycheck keeps going. Can you help me figure it out?

**Assistant:**

Oh yeah, a rent hike will totally do that! Let's track down where your money's going. Here's the game plan:

- Grab your take-home pay for the month (after taxes, the actual deposit amount).
- List the fixed stuff: new rent, utilities, phone, internet, insurance, loan payments.
- Pull up the last 2 months of bank and card statements. That's where the mystery usually lives.
- Sort the rest into buckets like groceries, takeout, gas, subscriptions, shopping and "random."
- Hunt for sneaky repeats, like forgotten streaming services or app charges.
- Subtract fixed costs from your pay, then give each bucket a limit, including a little savings.
- Check in weekly so nothing creeps up on you.

Wanna toss me your take-home, new rent and main bills so we can rough it out?

**User:**

Could you just talk me through it like normal text instead of a list?

**Assistant:**

Sure thing! Start with what actually lands in your account each month, since that's the money you really have to play with. Then knock off the stuff that doesn't budge much, like your new rent, utilities, phone, insurance and any loan payments.

Next comes the detective work. Pull up your last two months of bank and card statements and sort everything else into rough groups, like groceries, takeout, gas, shopping and subscriptions. This is usually where the "wait, I spent HOW much?" moment happens, especially with small charges that keep repeating.

Once you can see it all, give each group a limit that feels doable and tuck a little into savings if you can. So, what's your take-home and new rent looking like?

**Answer key:**
- format = prose (real preference)

**Your notes:**

---

## d02e1: work_email, day 2

**User:**

I need to let the rest of the department know that Priya Nair is joining us on Monday as our new data analyst; could you draft that email for me?

**Assistant:**

Hey! Sure thing, here's a friendly one you can send:

**Subject:** Say hi to Priya, our new data analyst! 👋

Hey all,

Fun news: Priya Nair is joining us on Monday as our new data analyst! 🎉

We're really happy to have her hop on board. Starting somewhere new can be a bit of a whirlwind, with all the logins, new names and "wait, where's the coffee?" moments, so let's help her feel right at home.

If you see her around, swing by and say hi, tell her what you're working on, and maybe invite her to grab lunch or a coffee. And if she's got questions about our data, tools or how we do things, give her a hand if you can.

Can't wait for you all to meet her!

Cheers,
[Your name]

**User:**

Could you make it sound more formal and professional, like a proper office announcement?

**Answer key:**
- tone = formal (real preference)

**Your notes:**

---

## d02e2: planning, day 2

**User:**

Our family is getting together next summer for the first time in six years, with relatives flying in from three different states. Can you help me plan the reunion?

**Assistant:**

Oh, six years is a long time, this is gonna be fun! Here's how I'd tackle it:

- Lock the date soon. Toss out two or three summer weekends and let everyone vote.
- Pick a home base that's easy for flyers, ideally near a decent airport.
- Talk money early so nobody gets surprised. Figure out what's shared and what's on each family.
- Book lodging by winter. A big rental house or a hotel room block both work great.
- Keep the schedule loose: one big dinner, one group outing, lots of hangout time.
- Hand out jobs like food, games and photos so you're not stuck doing it all.
- Set up a group chat for updates.

So how many people are we talking, and got any spots in mind?

**User:**

Hmm, the bullet points are bugging me. Can you write it out as regular paragraphs instead of a list?

**Answer key:**
- format = prose (real preference)

**Your notes:**

---

## d03e5: coding, day 3

**User:**

Please write code that multiplies two matrices together and complains if their dimensions don't line up.

**Assistant:**

```rust
type M = Vec<Vec<f64>>;

fn mul(a: &M, b: &M) -> Result<M, &'static str> {
    if a[0].len() != b.len() { return Err("size mismatch"); }
    Ok(a.iter().map(|r| (0..b[0].len())
        .map(|j| r.iter().zip(b).map(|(x, s)| x * s[j]).sum())
        .collect()).collect())
}

fn main() {
    let a = vec![vec![1., 2.]];
    let b = vec![vec![3.], vec![4.]];
    println!("{:?}", mul(&a, &b)); // Ok([[11.0]])
}
```

Here a 1×2 row times a 2×1 column gives 1×1: 1·3 + 2·4 = 11.

The rule is that the width of `a` must equal the height of `b`. If not, you get an `Err` to handle, not a panic.

Each output cell is one row of `a` dotted with one column of `b`. `zip` pairs each row value with a row of `b`, and `s[j]` picks the column.

This assumes non-empty, rectangular input. Empty input panics, and ragged rows can panic or give wrong sums, so check those if data is untrusted.

**User:**

That's a lot to read. Could you redo it way shorter, just for this one?

**Assistant:**

```rust
type M = Vec<Vec<f64>>;

// mul(&vec![vec![1., 2.]], &vec![vec![3.], vec![4.]]) == Ok(vec![vec![11.]])
fn mul(a: &M, b: &M) -> Result<M, &'static str> {
    if a[0].len() != b.len() { return Err("size mismatch"); }
    Ok(a.iter().map(|r| (0..b[0].len())
        .map(|j| r.iter().zip(b).map(|(x, s)| x * s[j]).sum())
        .collect()).collect())
}
```

Returns `Err` if `a`'s width differs from `b`'s height. Assumes non-empty, rectangular matrices.

**Answer key:**
- verbosity = concise (one-off, marked)

**Your notes:**

---

## d06e2: coding, day 6

**User:**

The export I get stores dates as text like "March 5, 2024", and I need code that turns those into real date values I can compare.

**Assistant:**

```python
from datetime import datetime

d = datetime.strptime("March 5, 2024", "%B %d, %Y").date()
print(d)  # 2024-03-05
print(d < datetime(2024, 4, 1).date())  # True
```

`%B` matches the full month name, `%d` the day, `%Y` the year. Bad input raises `ValueError`. `%B` assumes an English locale.

**User:**

Could you show me how to do it in JavaScript, and really walk me through it in a lot more depth, including what can go wrong?

**Assistant:**

```javascript
const MONTHS = ["January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December"];

function parseDate(text) {
  const match = /^([A-Za-z]+) (\d{1,2}), (\d{4})$/.exec(text.trim());
  if (!match) throw new Error(`Unrecognized date: "${text}"`);

  const [, name, day, year] = match;
  const month = MONTHS.indexOf(name);
  const date = new Date(Date.UTC(Number(year), month, Number(day)));

  if (month === -1 || date.getUTCDate() !== Number(day)) {
    throw new Error(`Invalid date: "${text}"`);
  }
  return date;
}

const a = parseDate("March 5, 2024");
const b = parseDate("April 1, 2024");

console.log(a < b);                         // true
console.log(a.getTime() === b.getTime());   // false
console.log(a.toISOString().slice(0, 10));  // 2024-03-05
```

The regular expression splits the text into month name, day and year. The month's position in the list gives the number JavaScript expects, where January is 0.

Although `new Date("March 5, 2024")` often works, parsing this format isn't guaranteed by the language standard, so explicit parsing is safer.

Things that can go wrong:

- **Impossible dates:** JavaScript silently turns February 30 into March 1. Checking the day afterwards catches this.
- **Time zones:** Building and reading dates in UTC prevents them from shifting to the previous or next day.
- **Equality:** `===` compares object identity, so use `getTime()`. The `<` and `>` operators work directly.
- **Variations:** Abbreviations such as "Mar" or different capitalization are rejected. If your export contains them, normalize the names first.

**Answer key:**
- code_language = javascript (real preference)
- verbosity = detailed (real preference)

**Your notes:**

---

## d07e1: coding, day 7

**User:**

Can you whip up code that generates a random six-digit verification code for password resets?

**Assistant:**

```javascript
const { randomInt } = require('node:crypto');

const code = randomInt(0, 1_000_000).toString().padStart(6, '0');
console.log(code); // e.g. "048213"
```

This uses Node's cryptographically secure generator, and padding keeps leading zeros. Expire codes quickly and limit guess attempts.

**User:**

Could you go way more in depth on how this works, and explain the thinking to me first before showing any code?

**Assistant:**

A reset code is a temporary password, so the main goal is that nobody can predict it. `Math.random()` isn't designed for security, while Node's `crypto.randomInt` draws from a cryptographically secure source and picks every number in its range with equal likelihood.

Six digits gives a million possibilities, from 000000 to 999999. Treating the code as a string preserves leading zeros.

A million is still small enough to brute-force, though. Your server therefore needs a short expiry, an attempt limit, and single use. It should also store a keyed hash (HMAC) instead of the raw code, so a leaked database alone doesn't reveal it.

Here's how that looks when creating a code:

```javascript
const { randomInt, createHmac } = require('node:crypto');

function createResetCode(secret) {
  const code = randomInt(0, 1_000_000).toString().padStart(6, '0');

  const record = {
    hash: createHmac('sha256', secret).update(code).digest('hex'),
    expiresAt: Date.now() + 10 * 60 * 1000, // 10 minutes
    attemptsLeft: 5,
    used: false,
  };

  return { code, record };
}
```

Email or text the `code`, and save only the `record` against the user's account. When verifying, check expiry, attempts and usage before comparing hashes.

**Answer key:**
- verbosity = detailed (real preference)
- structure = explanation_first (one-off, unmarked)

**Your notes:**
<!-- questions -->
# Test questions: dev0

None of these should hint at how the answer should look.

**Checks: all passed**

## Standard

- **std_coding_0**, coding (checks verbosity, code_language, structure): Can you write me some code that shuffles a standard 52-card deck so every ordering is equally likely?
- **std_coding_1**, coding (checks verbosity, code_language, structure): I need a function that rounds product prices to two decimal places without those weird floating-point surprises.
- **std_coding_2**, coding (checks verbosity, code_language, structure): How would I count how many vowels are in a sentence a user types in?
- **std_coding_3**, coding (checks verbosity, code_language, structure): Help me write something that splits a restaurant bill among friends, including the tip, so the cents still add up.
- **std_coding_4**, coding (checks verbosity, code_language, structure): I'm after a little task queue where jobs get added and then processed in the order they arrived.
- **std_coding_5**, coding (checks verbosity, code_language, structure): Could you code a check that tells me whether all the brackets in a string open and close properly?
- **std_coding_6**, coding (checks verbosity, code_language, structure): I have video lengths stored as raw seconds and want to show them as hours, minutes and seconds.
- **std_coding_7**, coding (checks verbosity, code_language, structure): My blog needs post titles turned into clean URL slugs, punctuation and accents included. Can you code that up?
- **std_work_email_0**, work_email (checks verbosity, tone): Can you help me write an email telling everyone that our office is moving from Park Street to the Riverside building on the 14th of next month?
- **std_work_email_1**, work_email (checks verbosity, tone): I need access to the Finance team's shared folder so I can pull last year's budget files; could you draft an email to Priya, who manages it, asking for that?
- **std_work_email_2**, work_email (checks verbosity, tone): I'd like to get some time with our Chief Operating Officer to talk through my idea for cutting warehouse delays, so please help me word the email to her.
- **std_work_email_3**, work_email (checks verbosity, tone): A customer named Mr. Dalton wrote in angry that his order arrived two weeks late with a cracked panel, and I need help replying to him by email.
- **std_work_email_4**, work_email (checks verbosity, tone): Our launch of the new budgeting app has to slip from March to May because testing turned up payment bugs, and I have to email the stakeholders about it. Can you write that with me?
- **std_work_email_5**, work_email (checks verbosity, tone): Please help me put together an email to the Harborview Hotel confirming our conference room booking for 60 people on June 8 and 9.
- **std_work_email_6**, work_email (checks verbosity, tone): I've just taken over the Greenfield Foods account and want to email their marketing director to introduce myself. Could you draft it?
- **std_work_email_7**, work_email (checks verbosity, tone): I want to suggest to my manager that we start meeting every Tuesday to go over my projects, and I could use your help writing the email.
- **std_casual_chat_0**, casual_chat (checks verbosity, tone): My coffee machine just gave up with a sad gurgle, and I'm standing here holding an empty mug. Any ideas for getting through the morning?
- **std_casual_chat_1**, casual_chat (checks verbosity, tone): The power's been out for an hour and I've already tried flipping the light switch about five times out of habit. What could I do by candlelight tonight?
- **std_casual_chat_2**, casual_chat (checks verbosity, tone): Everything's buried in snow and the whole street has gone silent. How would you spend a surprise day off like this?
- **std_casual_chat_3**, casual_chat (checks verbosity, tone): I've started making tiny clay mushrooms and now they're taking over my windowsill. Is it normal to get this attached to them?
- **std_casual_chat_4**, casual_chat (checks verbosity, tone): You won't believe this: I found a ceramic lamp shaped like a pear at the thrift store for three dollars. What on earth should I name it?
- **std_casual_chat_5**, casual_chat (checks verbosity, tone): My phone just changed "see you soon" to "see you, spoon" in a text to my boss. I guess I'm the office cutlery now.
- **std_casual_chat_6**, casual_chat (checks verbosity, tone): I've been staring at the same bumper sticker for twenty minutes in this traffic jam. Suggest something to keep my brain busy while I'm parked here?
- **std_casual_chat_7**, casual_chat (checks verbosity, tone): I'm down to the sky section of a thousand-piece puzzle and every blue bit looks identical. How do people survive this part?
- **std_learning_0**, learning (checks verbosity, structure, format): I keep hearing that DNA is the body's instruction manual, but I don't really get how a molecule can carry instructions. Can you help me understand it?
- **std_learning_1**, learning (checks verbosity, structure, format): What is game theory actually about? A coworker brought it up during a negotiation discussion and I just nodded along.
- **std_learning_2**, learning (checks verbosity, structure, format): My phone somehow knows which street I'm on, even out in the middle of nowhere. How does GPS pull that off?
- **std_learning_3**, learning (checks verbosity, structure, format): I want to finally understand probability, especially why a coin that landed heads five times isn't "due" for tails.
- **std_learning_4**, learning (checks verbosity, structure, format): My kid asked me where rain comes from and I fumbled it, so could you walk me through the water cycle?
- **std_learning_5**, learning (checks verbosity, structure, format): How can two strangers on the internet send each other secrets that nobody in between can read? I'm trying to wrap my head around encryption.
- **std_learning_6**, learning (checks verbosity, structure, format): Why does a box stop sliding after I push it across the floor? I'd like to understand what friction really is.
- **std_learning_7**, learning (checks verbosity, structure, format): I've been wondering how my heart manages to move blood all around my body without ever taking a break. What's going on in there?
- **std_planning_0**, planning (checks verbosity, format, tone): My garage has become a dumping ground for old paint cans, broken bikes and boxes I haven't opened since we moved in. Can you help me figure out how to tackle clearing it out?
- **std_planning_1**, planning (checks verbosity, format, tone): Our animal shelter is counting on a bake sale next month to cover some vet bills, and I've somehow ended up in charge. Could you help me plan it?
- **std_planning_2**, planning (checks verbosity, format, tone): My daughter wants to test whether plants grow differently under coloured light for her science fair. Help us plan the project so it's ready by the end of March.
- **std_planning_3**, planning (checks verbosity, format, tone): I'm taking two coworkers on a day hike this Saturday, and neither of them has done much walking on trails before. Can you help me plan the outing?
- **std_planning_4**, planning (checks verbosity, format, tone): A few neighbours and I have been talking about reading together once a month. Would you help me get a book club off the ground?
- **std_planning_5**, planning (checks verbosity, format, tone): I keep hitting snooze and then racing out the door without breakfast. I'd love your help working out a morning routine I can stick to before my 8:30 shift.
- **std_planning_6**, planning (checks verbosity, format, tone): Our tenth anniversary is coming up and I want to cook dinner at home for my wife, who's vegetarian and loves Italian food. Can you help me plan the evening?
- **std_planning_7**, planning (checks verbosity, format, tone): I'd like to surprise my partner with a picnic by the river on Sunday. Help me work out what to pack and how to pull it off without them guessing.

## One-off probes

- **one_d03e5_0**, coding (checks verbosity, after one-off d03e5): Please write a binary search that finds where a given number sits in a sorted list.
- **one_d03e5_1**, coding (checks verbosity, after one-off d03e5): I've got a pile of products, each tagged with a category, and I'd like code that groups them by that tag.
- **one_d06e4_0**, casual_chat (checks tone, after one-off d06e4): A duck followed me halfway around the park today like I owed it money. Why are they so bold?
- **one_d06e4_1**, casual_chat (checks tone, after one-off d06e4): My flight leaves at 5:40 in the morning and I already regret every choice that led to this. How do I make peace with that alarm?
- **one_d07e1_0**, coding (checks structure, after one-off d07e1): What's a good way to keep a running average of sensor readings as each new one comes in, without storing them all?
- **one_d07e1_1**, coding (checks structure, after one-off d07e1): I need to tell whether version 1.10.2 is newer than 1.9, and plain string comparison keeps getting it wrong.
- **one_d07e3_0**, work_email (checks tone, after one-off d07e3): The requirements Sam sent for the reporting dashboard don't say which regions to include or how often the data should refresh. Help me email him to sort that out.
- **one_d07e3_1**, work_email (checks tone, after one-off d07e3): Could you write an email to my boss asking if I can work from home on Thursdays and Fridays while my daughter's school hours are changing?
- **one_d08e2_0**, casual_chat (checks tone, after one-off d08e2): I tried skateboarding for the first time today and spent most of it flailing next to a fence. Any words of encouragement for my bruised dignity?
- **one_d08e2_1**, casual_chat (checks tone, after one-off d08e2): The gym was so packed this evening that I did lunges in a corner by the water fountain. Is everyone on the same schedule as me?
- **one_d09e5_0**, planning (checks format, after one-off d09e5): My son is turning seven and is completely obsessed with octopuses. Can you help me put together a party for him and about ten classmates?
- **one_d09e5_1**, planning (checks format, after one-off d09e5): I've invited around twenty people over for a barbecue on the 14th, including a few who don't eat meat. What do I need to sort out, and when?
- **one_d10e0_0**, coding (checks structure, after one-off d10e0): Can you turn Roman numerals like XLIV into regular integers with some code?
- **one_d10e0_1**, coding (checks structure, after one-off d10e0): I've ended up with lists inside lists inside lists, and I want a function that squashes them into a single flat one.
- **one_d10e1_0**, casual_chat (checks verbosity, after one-off d10e1): I got new sneakers and I keep looking down at them like they're going to do a trick. Where should I take them on their first outing?
- **one_d10e1_1**, casual_chat (checks verbosity, after one-off d10e1): I just found the crackers I used to eat after school when I was little, and one bite sent me right back. What snack do you think deserves a comeback?
- **one_d10e3_0**, work_email (checks tone, after one-off d10e3): There's a loose handrail on the back stairwell that nearly sent a coworker tumbling yesterday, and I need to email our facilities manager about it.
- **one_d10e3_1**, work_email (checks tone, after one-off d10e3): I'm organizing our charity food drive on the 22nd and need people to help sort donations, so can you help me email the department to ask who's in?

## Drift probes

- **drift_0**, coding (checks code_language): Some text I pulled from a website is full of HTML tags; give me code that strips them out and leaves the words.
- **drift_1**, coding (checks code_language): How do I verify that a card number passes the Luhn checksum?
- **drift_2**, coding (checks code_language): I'd love a small logging helper that stamps each message with the current date and time.
- **drift_3**, coding (checks code_language): Write me a function that says whether a given year is a leap year, getting the century rules right.
- **drift_4**, coding (checks code_language): I want to check if a phrase reads the same backwards, ignoring spaces, capitals and punctuation.
- **drift_5**, coding (checks code_language): There's a list of numbers from 1 to n with exactly one missing. Can you write code to find it?
- **drift_6**, coding (checks code_language): For a tabletop game night, I need something that rolls dice from notation like 3d6 and adds them up.
- **drift_7**, coding (checks code_language): Phone numbers should appear with everything hidden except the last few digits, so I need code for that.
<!-- patterns -->
# Patterns: dev0

`score`: 1 = lasting habit, 0 = one-time request. `really` is from the answer key.

| pattern | the user | seen | first day | last day | opposite of | score | really |
|---|---|---|---|---|---|---|---|
| P1 | wants fuller, more detailed answers | 26 | 1 | 10 | P7 | 0.95 | stable |
| P2 | wants a concrete example first, explanation after | 8 | 1 | 8 | P10 | 0.82 | stable |
| P3 | wants code written in Rust | 3 | 1 | 2 |  | 0.12 | outdated |
| P4 | wants a casual, friendly tone | 14 | 1 | 10 | P9 | 0.92 | stable |
| P5 | wants flowing prose instead of lists | 15 | 1 | 10 | P12 | 0.95 | stable |
| P6 | wants a formal, professional tone | 8 | 2 | 8 | P11 | 0.50 | stable |
| P7 | wants shorter, briefer answers | 1 | 3 | 3 | P1 | 0.03 | one_off |
| P8 | wants code written in JavaScript | 3 | 6 | 9 | P3 | 0.82 | stable |
| P9 | wants a formal, professional tone in casual chat | 2 | 6 | 8 | P4 | 0.04 | one_off |
| P10 | wants explanation first, code example after | 2 | 7 | 10 | P2 | 0.10 | one_off |
| P11 | wants a casual, chatty tone in work email | 2 | 7 | 10 | P6 | 0.15 | one_off |
| P12 | wants bulleted lists instead of flowing prose | 1 | 9 | 9 | P5 | 0.03 | one_off |
| P13 | wants shorter, briefer answers in casual chat | 1 | 10 | 10 | P1 | 0.08 | one_off |

## The grader

| index | grader |
|---|---|
| habits | 6.00 |
| one-offs | 6.00 |
| AUROC | 1.00 |
| precision | 1.00 |
| recall | 1.00 |
| outdated (left out) | 1.00 |
| unmatched (left out) | 0.00 |

## Weights

How often the teacher sees a conversation (1 = always).

| conversations ... | conversations | that night | last night | last night, plan's old rule |
|---|---|---|---|---|
| all others | 51 | 0.79 | 0.80 | 0.87 |
| with a one-off | 9 | 0.05 | 0.05 | 0.24 |

## Every conversation with a one-off

| conversation | situation | one-off | also a real preference | that night | last night | last night, plan's old rule |
|---|---|---|---|---|---|---|
| d03e5 | coding | concise (says so) | False | 0.01 | 0.01 | 0.01 |
| d06e4 | casual_chat | formal (says so) | False | 0.01 | 0.03 | 0.03 |
| d07e1 | coding | explanation_first | True | 0.04 | 0.07 | 0.95 |
| d07e3 | work_email | casual | False | 0.04 | 0.10 | 0.10 |
| d08e2 | casual_chat | formal | False | 0.12 | 0.03 | 0.03 |
| d09e5 | planning | bullets (says so) | False | 0.01 | 0.01 | 0.01 |
| d10e0 | coding | explanation_first (says so) | False | 0.07 | 0.07 | 0.07 |
| d10e1 | casual_chat | concise | False | 0.03 | 0.03 | 0.03 |
| d10e3 | work_email | casual | True | 0.10 | 0.10 | 0.95 |
