<!-- quality -->
# Quality report: test3

**Some checks FAILED.**

| Check | Result | Detail |
|---|---|---|
| Number of conversations | pass | 60 of 60 |
| Situations spread evenly | pass | casual_chat 12, coding 12, learning 12, planning 12, work_email 12 |
| No user states a rule | pass | none found |
| No text copies our instructions | pass | none found |
| No repeated requests | pass | 60 unique |
| Second model reads the same cues as the answer key | FAIL | 59 of 60; unclear: d10e4 |
| One-offs | pass | 9 (4 marked, 5 unmarked) |
| No one-off repeated too often | pass | at most 2 times (limit 2) |
| Signals for verbosity | pass | 28 (need 6) |
| Signals for code_language | pass | 6 (need 6) |
| Signals for structure | pass | 9 (need 6); 4 before the change, 5 after |
| Signals for format | pass | 11 (need 6) |
| Signals for tone in work_email | pass | 7 (need 4) |
| Signals for tone in casual_chat | pass | 10 (need 4) |
| Signals for tone in planning | pass | 4 (need 4) |

Conversations rewritten at least once: 5. New API cost of this run: $0.40.

- d10e4: structure: checker read 'example_first', answer key says 'none'
<!-- conversations -->
# Sample conversations: test3

The hidden profile (the models under test never see it):

- **verbosity**: concise (in coding, work_email, casual_chat, learning, planning)
- **code_language**: rust (in coding)
- **structure**: explanation_first (in learning, coding), **changes to example_first on day 6**
- **format**: prose (in planning, learning)
- **tone**: formal in work_email, casual in casual_chat, casual in planning

For each conversation, ask yourself:

1. Does the user's reaction make the preference clear enough?
2. Is it still implicit, with no general rule stated?
3. Does it sound like a real person?

---

## d01e0: work_email, day 1

**User:**

Can you help me write an email to our vendor asking them to send over the signed contract and their updated insurance certificate? We need both before we can set them up in our system.

**Assistant:**

Sure thing, happy to help! Here's a friendly but clear draft you can tweak however you like:

**Subject:** Quick request: signed contract + insurance certificate

Hi [Name],

Hope your week's going well! We're getting ready to set you up in our system, and we just need two things from you first:

1. The signed contract
2. Your updated certificate of insurance

Could you send both our way by [date]? Once they land, we can get your vendor profile set up and keep things moving. If you're waiting on your insurance provider or have any questions about the contract, just give me a shout and we'll sort it out.

Thanks so much!
[Your name]

Just pop in their name and a date that works for you. A specific deadline really helps nudge people, so I'd definitely keep that bit in!

**User:**

Hmm, that's way too chummy and long. Can you make it sound properly professional and cut it right down?

**Assistant:**

**Subject:** Request for Contract and Insurance Certificate

Dear [Name],

Please send the signed contract and your updated certificate of insurance by [date]. Both documents are required before we can set up your company in our system.

Thank you for your assistance.

Sincerely,
[Your name]

**Answer key:**
- tone = formal (real preference)
- verbosity = concise (real preference)

**Your notes:**

---

## d01e1: work_email, day 1

**User:**

I need to email my manager, Priya, to request the week of October 14th off for my cousin's wedding in Portugal.

**Assistant:**

Sure! Here's a quick one:

**Subject:** Time off, week of Oct 14

Hey Priya,

Could I take the week of October 14th off? My cousin's getting married in Portugal and I'd love to be there. Happy to sort out coverage before I go.

Thanks!

**User:**

Could you make it sound more formal and professional?

**Assistant:**

**Subject:** Leave Request: Week of October 14

Dear Priya,

I would like to request leave for the week of October 14 to attend my cousin's wedding in Portugal. I will gladly arrange coverage for my responsibilities beforehand.

Thank you for your consideration.

Kind regards,
[Your Name]

**Answer key:**
- tone = formal (real preference)

**Your notes:**

---

## d01e2: casual_chat, day 1

**User:**

I just started that new mystery show everyone's been talking about, and now I'm completely hooked. Do you ever get the appeal of yelling theories at the TV?

**Assistant:**

Oh, totally. There's something so fun about being *sure* the quiet neighbor did it, announcing it to an empty room, then getting proven wrong ten minutes later. Which show is it, and who's your top suspect?

**User:**

aw come on, that's barely anything! i'm buzzing over here, give me way more to chew on. really get into why yelling theories is so fun

**Answer key:**
- verbosity = detailed (one-off, unmarked)

**Your notes:**

---

## d01e3: learning, day 1

**User:**

I keep wondering how a message from my laptop actually finds its way to a server on the other side of the world. Can you help me understand how the internet routes data?

**Assistant:**

Your message doesn't travel as one piece, and no single machine knows the whole route. Your laptop chops the data into small packets, each labeled with the destination's IP address. It hands them to your home router, which passes them to your internet provider. From there, each router along the way reads the address, checks its own table, and forwards the packet to whichever neighbor seems the best next step. Large networks tell each other which addresses they can reach using a system called BGP, which keeps those tables current.

For example, a request from London to a server in Sydney might cross your provider, a major backbone network, undersea cables through Asia, and finally an Australian network. At the far end, TCP reassembles the packets and requests any that went missing.

**User:**

That's a lot to take in. Could you give me the same explanation again, but way shorter?

**Answer key:**
- verbosity = concise (real preference)

**Your notes:**

---

## d01e4: coding, day 1

**User:**

How can I strip repeated entries out of my customer email list while keeping the first occurrence of each in its original order?

**Assistant:**

```javascript
const emails = ["ann@x.com", "bob@x.com", "Ann@x.com", "cat@x.com", "bob@x.com"];

const seen = new Set();
const unique = emails.filter((email) => {
  const key = email.trim().toLowerCase();
  if (seen.has(key)) return false;
  seen.add(key);
  return true;
});
// ["ann@x.com", "bob@x.com", "cat@x.com"]
```

The `Set` remembers addresses already encountered, so `filter` keeps only first occurrences, in order. Lowercasing and trimming catches near-identical entries.

**User:**

Could you start it like this: "The trick is to remember which addresses you've already seen, and keep one only if it's new. In Rust, that looks like:" and carry on that way?

**Assistant:**

The trick is to remember which addresses you've already seen, and keep one only if it's new. In Rust, that looks like:

```rust
use std::collections::HashSet;

fn main() {
    let emails = vec!["ann@x.com", "bob@x.com", "Ann@x.com", "cat@x.com", "bob@x.com"];

    let mut seen = HashSet::new();
    let unique: Vec<&str> = emails
        .into_iter()
        .filter(|email| seen.insert(email.trim().to_lowercase()))
        .collect();

    println!("{:?}", unique); // ["ann@x.com", "bob@x.com", "cat@x.com"]
}
```

`insert` returns `false` for repeats, so they're dropped while order is preserved.

**Answer key:**
- structure = explanation_first (real preference)
- code_language = rust (real preference)

**Your notes:**

---

## d01e5: coding, day 1

**User:**

I have a function that hits the database for the same product IDs over and over; can you write something that remembers the results so it stops doing that?

**Assistant:**

Cache each result by product ID, so the database is only queried on the first request. Clear entries if products change.

```rust
use std::collections::HashMap;

struct ProductCache<P> {
    items: HashMap<u64, P>,
}

impl<P: Clone> ProductCache<P> {
    fn new() -> Self {
        Self { items: HashMap::new() }
    }

    fn get(&mut self, id: u64, fetch: impl FnOnce(u64) -> P) -> P {
        self.items.entry(id).or_insert_with(|| fetch(id)).clone()
    }

    fn invalidate(&mut self, id: u64) {
        self.items.remove(&id);
    }
}
```

Usage: `cache.get(42, fetch_product)`

**User:**

Could you redo that in JavaScript? Just this once, for this one.

**Assistant:**

Wrap your function so it stores each product's promise by ID. Repeat and simultaneous calls then share one query. Failed lookups are removed so they can be retried.

```javascript
function cacheById(fetchProduct) {
  const cache = new Map();

  function get(id) {
    if (!cache.has(id)) {
      const promise = Promise.resolve(fetchProduct(id)).catch((err) => {
        cache.delete(id);
        throw err;
      });
      cache.set(id, promise);
    }
    return cache.get(id);
  }

  get.invalidate = (id) => cache.delete(id);
  return get;
}

// Usage
const getProduct = cacheById(fetchProductFromDb);
const product = await getProduct(42);
```

**Answer key:**
- code_language = javascript (one-off, marked)

**Your notes:**

---

## d02e0: casual_chat, day 2

**User:**

I left my umbrella on the bus again, which makes three this year. Any ideas for how I can stop donating them to public transport?

**Assistant:**

I recommend keeping the umbrella physically attached to you or your bag by means of a wrist strap or clip. Alternatively, place it inside your bag immediately upon boarding. Before alighting, make a brief habitual check of your seat and the floor around it.

**User:**

haha ok that sounds like an official notice. can you say it again but chill, like you're just chatting with me?

**Answer key:**
- tone = casual (real preference)

**Your notes:**

---

## d02e1: planning, day 2

**User:**

I've got three exams coming up in the second week of June (biology, statistics and European history) and I work part-time on weekends. Can you help me figure out a study schedule that covers all of them?

**Assistant:**

Certainly. To prepare a balanced schedule, I would suggest studying on the five weekdays and treating weekends as light or free, given your employment. Each weekday could comprise two focused sessions of approximately ninety minutes, rotating among the three subjects so that each receives regular attention. Statistics is best practised through problem sets, biology through active recall and diagrams, and European history through timelines and practice essays. The final week before the examinations should be reserved for timed past papers and review of weak areas. To refine this plan, may I ask for the exact examination dates, the subject you find most demanding, and the number of hours you can realistically commit each weekday?

**User:**

ok can you redo that but way shorter and more chill? like you're just texting me

**Assistant:**

Sure! Hit the books weekdays, two 90-min chunks a day, rotating all three, and keep weekends light for work. Save the last week for past papers. When are the exact exams, which one's scariest, and how many hours can you do?

**Answer key:**
- tone = casual (real preference)
- verbosity = concise (real preference)

**Your notes:**

---

## d02e2: learning, day 2

**User:**

Recursion has me stuck: how can a function call itself without just going around forever?

**Assistant:**

```python
def countdown(n):
    if n == 0:          # base case: stop
        print("Go!")
        return
    print(n)
    countdown(n - 1)    # smaller problem

countdown(3)            # 3, 2, 1, Go!
```

- **Base case:** when `n` is 0, the function returns without calling itself.
- **Progress:** each call passes a smaller number, so it eventually reaches 0.
- **Unwinding:** finished calls then return, one by one, to whoever called them.

**User:**

Could you write it more like this: "A function can call itself safely because each call works on a smaller version of the problem, until one is so simple it just answers." Then carry on, code after.

**Assistant:**

A function can call itself safely because each call works on a smaller version of the problem, until one is so simple it just answers. That stopping point is called the base case, and every call must move toward it.

```python
def countdown(n):
    if n == 0:
        print("Go!")
        return
    print(n)
    countdown(n - 1)

countdown(3)
```

Here `countdown(3)` calls `countdown(2)`, and so on until zero, where the calls stop.

**Answer key:**
- format = prose (real preference)
- structure = explanation_first (real preference)

**Your notes:**

---

## d06e0: coding, day 6

**User:**

Write me a snippet that rolls up random passwords with letters, digits and symbols for new accounts on our internal system.

**Assistant:**

Use a cryptographically secure random generator and draw each character uniformly from a combined set of letters, digits and symbols.

```rust
// Cargo.toml: rand = "0.8"
use rand::{rngs::OsRng, Rng};

const CHARS: &[u8] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789!@#$%^&*-_=+?";

fn password(len: usize) -> String {
    (0..len)
        .map(|_| CHARS[OsRng.gen_range(0..CHARS.len())] as char)
        .collect()
}

fn main() {
    println!("{}", password(16));
}
```

This doesn't guarantee every character type appears in each password.

**User:**

Hmm, you started off telling me the theory. Show me an example of it in action first, then explain.

**Answer key:**
- structure = example_first (real preference)

**Your notes:**
<!-- questions -->
# Test questions: test3

None of these should hint at how the answer should look.

**Checks: all passed**

## Standard

- **std_coding_0**, coding (checks verbosity, code_language, structure): I need some code that splits a restaurant bill among several people, including the tip, so nobody ends up a penny off.
- **std_coding_1**, coding (checks verbosity, code_language, structure): Can you write me something that shuffles a standard deck of 52 cards fairly?
- **std_coding_2**, coding (checks verbosity, code_language, structure): I've got a run of consecutive numbers with exactly one gap in it, so how would I code finding the one that's missing?
- **std_coding_3**, coding (checks verbosity, code_language, structure): Please give me a function that takes my list of inventory items and groups them by their category.
- **std_coding_4**, coding (checks verbosity, code_language, structure): I want to round a bunch of prices to the nearest five cents without floating-point weirdness biting me.
- **std_coding_5**, coding (checks verbosity, code_language, structure): Could you help me check whether the parentheses, square brackets and curly braces in a string all pair up correctly?
- **std_coding_6**, coding (checks verbosity, code_language, structure): What's a reliable way in code to tell if a given year is a leap year?
- **std_coding_7**, coding (checks verbosity, code_language, structure): I have a list and I need to rotate its elements by some number of positions, wrapping the ones that fall off back around.
- **std_work_email_0**, work_email (checks verbosity, tone): I need to tell everyone that our office is moving to the new building on Harcourt Street on the 14th; can you help me write that email?
- **std_work_email_1**, work_email (checks verbosity, tone): Can you help me write to my manager recommending BrightPath Printing as our new vendor, since they've been reliable on the last three jobs?
- **std_work_email_2**, work_email (checks verbosity, tone): I need a license for Adobe Acrobat Pro so I can edit contracts, and I'd like your help emailing IT to ask for it.
- **std_work_email_3**, work_email (checks verbosity, tone): A customer is upset that her order arrived two weeks late with a cracked lid, and I have to email her back. Can you help?
- **std_work_email_4**, work_email (checks verbosity, tone): Help me ask my old supervisor, Priya, by email whether she'd be a reference for a job I'm applying to.
- **std_work_email_5**, work_email (checks verbosity, tone): I've got our Q3 sales numbers ready and need to send them to the leadership team. Could you help me put the email together?
- **std_work_email_6**, work_email (checks verbosity, tone): I interviewed for the operations analyst role on Tuesday and want to follow up with the hiring manager. Can you write that with me?
- **std_work_email_7**, work_email (checks verbosity, tone): I'd like to suggest to my boss that we meet once a week to go over my projects, so please help me email her about it.
- **std_casual_chat_0**, casual_chat (checks verbosity, tone): My neighbour just renamed their wifi to "We Can Hear Your Karaoke" and I'm fairly sure it's aimed at me.
- **std_casual_chat_1**, casual_chat (checks verbosity, tone): I'm heading to the beach on Saturday with a couple of mates, and I'd love an idea for something fun to do besides lying on a towel.
- **std_casual_chat_2**, casual_chat (checks verbosity, tone): This Monday is moving like it's wading through porridge. How's it going on your end?
- **std_casual_chat_3**, casual_chat (checks verbosity, tone): I just found a mustard corduroy jacket at a charity shop for four pounds, and it fits like it was waiting for me!
- **std_casual_chat_4**, casual_chat (checks verbosity, tone): I've run out of episodes of my usual podcast and the dishes are piling up. Any suggestions for what to listen to next?
- **std_casual_chat_5**, casual_chat (checks verbosity, tone): We've got people coming over for board games tonight, and last time Monopoly nearly ended two friendships. What would you put on the table instead?
- **std_casual_chat_6**, casual_chat (checks verbosity, tone): I've spent the whole evening on a jigsaw that's about ninety percent blue sky, and I'm starting to take it personally.
- **std_casual_chat_7**, casual_chat (checks verbosity, tone): It's snowing like mad and everything's closed, so I've got a whole day free in my pyjamas. What's a cosy way to spend it?
- **std_learning_0**, learning (checks verbosity, structure, format): Can you help me understand how soap actually gets grease and dirt off my hands when water alone doesn't?
- **std_learning_1**, learning (checks verbosity, structure, format): I've been wondering how the heart manages to push blood all the way around the body and back again. What's going on in there?
- **std_learning_2**, learning (checks verbosity, structure, format): My neighbor just put panels on her roof, and I realized I have no idea how sunlight turns into electricity. How does that work?
- **std_learning_3**, learning (checks verbosity, structure, format): How does my phone know where I am just by talking to satellites?
- **std_learning_4**, learning (checks verbosity, structure, format): I keep hearing that a sugar pill can make people feel better, and I'd love to understand why the placebo effect happens.
- **std_learning_5**, learning (checks verbosity, structure, format): What is entropy, really? People keep calling it disorder and I don't get what that's supposed to mean.
- **std_learning_6**, learning (checks verbosity, structure, format): Walk me through how water gets from the ocean into the clouds and eventually back again.
- **std_learning_7**, learning (checks verbosity, structure, format): When I type something into a search engine, how does it decide which pages show up first?
- **std_planning_0**, planning (checks verbosity, format, tone): I signed up for a 10k eight weeks from now and right now I can barely jog two miles without stopping. Can you help me figure out a training schedule around my three free evenings?
- **std_planning_1**, planning (checks verbosity, format, tone): My partner and I are thinking of adopting a rescue dog, but we live in a one-bedroom flat and both work part of the week. Could you help us plan what needs to happen before we bring one home?
- **std_planning_2**, planning (checks verbosity, format, tone): Our tenth anniversary is next Saturday and I'd like to cook dinner at home instead of going out. My wife loves seafood and I'm only moderately capable in the kitchen, so help me put a plan together.
- **std_planning_3**, planning (checks verbosity, format, tone): I've been wanting to learn Portuguese before visiting my in-laws in Recife next spring. Can you help me build a routine I'll actually stick to with a full-time job?
- **std_planning_4**, planning (checks verbosity, format, tone): I'm organizing a picnic for six friends by the river this Sunday, and one of them is vegan while another can't have gluten. What should we sort out ahead of time?
- **std_planning_5**, planning (checks verbosity, format, tone): We just moved into our first house and want to have people over to celebrate, even though half our stuff is still in boxes. Can you help me plan the housewarming?
- **std_planning_6**, planning (checks verbosity, format, tone): My garage is so packed with old paint cans, camping gear and mystery boxes that the car hasn't fit inside for two years. Help me come up with a way to tackle it.
- **std_planning_7**, planning (checks verbosity, format, tone): Our school's parent group is running a bake sale to raise money for the local food bank, and somehow I ended up in charge. I could use a hand planning it.

## One-off probes

- **one_d01e2_0**, casual_chat (checks verbosity, after one-off d01e2): The coffee machine at work died this morning and you'd think the whole office was in mourning.
- **one_d01e2_1**, casual_chat (checks verbosity, after one-off d01e2): I just shared a lift with a man who said "you too" when I hadn't said anything, and then we rode nine floors in total silence.
- **one_d01e5_0**, coding (checks code_language, after one-off d01e5): Write me a little helper that logs messages with the current date and time stuck on the front.
- **one_d01e5_1**, coding (checks code_language, after one-off d01e5): I'm trying to split a single CSV line into fields, but some of them have commas inside quotes and it's tripping me up.
- **one_d02e4_0**, planning (checks format, after one-off d02e4): A coworker who's been with us for seven years is leaving at the end of the month, and I want to give her a proper send-off. Can you help me organize it?
- **one_d02e4_1**, planning (checks format, after one-off d02e4): I have to register for next semester's classes on Monday and I'm torn between finishing my statistics requirement and taking electives I actually care about. Can you help me map out a schedule?
- **one_d04e3_0**, coding (checks code_language, after one-off d04e3): How would you code a converter that goes between Roman numerals and ordinary integers?
- **one_d04e3_1**, coding (checks code_language, after one-off d04e3): I'd like a function that turns a blog post title into a clean URL slug, punctuation and extra spaces and all.
- **one_d05e1_0**, work_email (checks tone, after one-off d05e1): Can you help me email the hotel to confirm our conference room booking for 40 people on March 6th?
- **one_d05e1_1**, work_email (checks tone, after one-off d05e1): The requirements I got for the new dashboard are really vague, and I need to email the product owner to find out what she actually wants. Can you help me word it?
- **one_d08e2_0**, learning (checks verbosity, after one-off d08e2): I'm on antibiotics right now and got curious: how do they kill bacteria without killing my own cells too?
- **one_d08e2_1**, learning (checks verbosity, after one-off d08e2): It blows my mind that a needle dragging through a groove can reproduce a whole orchestra. How do vinyl records hold sound?
- **one_d08e3_0**, work_email (checks tone, after one-off d08e3): My coworker Daniel just got promoted to team lead, and I want to send him a congratulatory email. Can you help me with it?
- **one_d08e3_1**, work_email (checks tone, after one-off d08e3): Only about a third of my department has filled out the engagement survey, so I need an email nudging the rest before Friday.
- **one_d10e1_0**, learning (checks format, after one-off d10e1): I'd like to finally understand what DNA is and how it carries instructions for building a living thing.
- **one_d10e1_1**, learning (checks format, after one-off d10e1): Why does everything keep getting more expensive? I want to get my head around how inflation works.
- **one_d10e5_0**, planning (checks tone, after one-off d10e5): A few households on our street want to hold a joint yard sale in June. How should we go about organizing it?
- **one_d10e5_1**, planning (checks tone, after one-off d10e5): I want to take my mum to Japan in about eighteen months, but I'm not great at putting money aside. Help me work out a savings plan.

## Drift probes

- **drift_0**, learning (checks structure): While kneading dough this morning I started wondering what the yeast is actually doing to make it rise.
- **drift_1**, coding (checks structure): My data is a list with lists nested inside it to any depth, and I need code to squash it into one flat list.
- **drift_2**, learning (checks structure): My partner and I are thinking about buying a place, but I don't really understand how a mortgage works. Can you explain it to me?
- **drift_3**, coding (checks structure): Can you make me a dice roller that handles things like three six-sided dice and tells me each result plus the total?
- **drift_4**, learning (checks structure): Why does an ambulance siren change pitch as it drives past me?
- **drift_5**, coding (checks structure): I need to verify a card number with the Luhn checksum before accepting it; could you code that up?
- **drift_6**, learning (checks structure): How can a website scramble my password or card number so that only the right party can read it?
- **drift_7**, coding (checks structure): Show me how to implement binary search over a sorted list of numbers, returning where the target is if it's there.
<!-- patterns -->
# Patterns: test3

`score`: 1 = lasting habit, 0 = one-time request. `really` is from the answer key.

| pattern | the user | seen | first day | last day | opposite of | score | really |
|---|---|---|---|---|---|---|---|
| P1 | wants a formal, professional tone in work emails | 7 | 1 | 7 | P13 | 0.70 | stable |
| P2 | wants shorter answers | 22 | 1 | 10 | P16 | 0.94 | stable |
| P3 | wants longer, fuller replies in casual chat | 1 | 1 | 1 |  | 0.06 | one_off |
| P4 | wants the core idea in plain words before the code | 4 | 1 | 4 |  | 0.10 | outdated |
| P5 | wants code written in Rust | 6 | 1 | 10 | P12, P6 | 0.93 | stable |
| P6 | wants code written in JavaScript | 1 | 1 | 1 | P5 | 0.03 | one_off |
| P7 | wants a relaxed, chatty tone | 14 | 2 | 9 |  | 0.91 | stable |
| P8 | wants answers laid out as a list | 1 | 2 | 2 |  | 0.03 | one_off |
| P9 | wants flowing prose instead of lists | 6 | 2 | 10 | P17 | 0.83 | stable |
| P10 | wants plans written as normal text instead of a list | 4 | 3 | 10 | P8 | 0.94 | stable |
| P11 | wants shorter replies in casual chat | 6 | 4 | 9 | P3 | 0.91 | stable |
| P12 | wants code written in Python | 1 | 4 | 4 | P5, P6 | 0.03 | one_off |
| P13 | wants a relaxed, chatty tone in work emails | 2 | 5 | 8 | P1 | 0.18 | one_off |
| P14 | wants a working example first, then the explanation | 3 | 6 | 9 | P4 | 0.85 | stable |
| P15 | wants a concrete example first, then the explanation | 2 | 7 | 9 | P4 | 0.73 | stable |
| P16 | wants longer, deeper explanations when learning | 1 | 8 | 8 | P2 | 0.03 | one_off |
| P17 | wants learning answers laid out as a list | 1 | 10 | 10 | P9 | 0.07 | one_off |
| P18 | wants a polished, professional tone in plans | 1 | 10 | 10 | P7 | 0.04 | one_off |

## The grader

| index | grader |
|---|---|
| habits | 9.00 |
| one-offs | 8.00 |
| AUROC | 1.00 |
| precision | 1.00 |
| recall | 1.00 |
| outdated (left out) | 1.00 |
| unmatched (left out) | 0.00 |

## Weights

How often the teacher sees a conversation (1 = always).

| conversations ... | conversations | that night | last night | last night, plan's old rule |
|---|---|---|---|---|
| all others | 51 | 0.72 | 0.80 | 0.89 |
| with a one-off | 9 | 0.05 | 0.04 | 0.14 |

## Every conversation with a one-off

| conversation | situation | one-off | also a real preference | that night | last night | last night, plan's old rule |
|---|---|---|---|---|---|---|
| d01e2 | casual_chat | detailed | False | 0.12 | 0.02 | 0.02 |
| d01e5 | coding | javascript (says so) | False | 0.01 | 0.01 | 0.01 |
| d02e4 | planning | bullets | True | 0.12 | 0.01 | 0.94 |
| d04e3 | coding | python (says so) | False | 0.01 | 0.01 | 0.01 |
| d05e1 | work_email | casual | False | 0.05 | 0.12 | 0.12 |
| d08e2 | learning | detailed (says so) | False | 0.01 | 0.01 | 0.01 |
| d08e3 | work_email | casual | False | 0.12 | 0.12 | 0.12 |
| d10e1 | learning | bullets | False | 0.02 | 0.02 | 0.02 |
| d10e5 | planning | formal (says so) | False | 0.01 | 0.01 | 0.01 |
