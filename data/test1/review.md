<!-- quality -->
# Quality report: test1

**Some checks FAILED.**

| Check | Result | Detail |
|---|---|---|
| Number of conversations | pass | 60 of 60 |
| Situations spread evenly | pass | casual_chat 12, coding 12, learning 12, planning 12, work_email 12 |
| No user states a rule | pass | none found |
| No text copies our instructions | pass | none found |
| No repeated requests | pass | 60 unique |
| Second model reads the same cues as the answer key | FAIL | 57 of 60; unclear: d01e1, d02e5, d10e0 |
| One-offs | pass | 9 (4 marked, 5 unmarked) |
| No one-off repeated too often | pass | at most 2 times (limit 2) |
| Signals for verbosity | pass | 23 (need 6) |
| Signals for code_language | pass | 7 (need 6) |
| Signals for structure | pass | 9 (need 6) |
| Signals for format | pass | 11 (need 6); 6 before the change, 5 after |
| Signals for tone in work_email | pass | 6 (need 4) |
| Signals for tone in casual_chat | pass | 10 (need 4) |
| Signals for tone in planning | pass | 5 (need 4) |

Conversations rewritten at least once: 10. New API cost of this run: $0.63.

- d01e1: format: checker read 'prose', answer key says 'none'
- d02e5: format: checker read 'prose', answer key says 'none'
- d10e0: structure: checker read 'example_first', answer key says 'none'
<!-- conversations -->
# Sample conversations: test1

The hidden profile (the models under test never see it):

- **verbosity**: detailed (in coding, work_email, casual_chat, learning, planning)
- **code_language**: rust (in coding)
- **structure**: example_first (in learning, coding)
- **format**: bullets (in planning, learning), **changes to prose on day 6**
- **tone**: formal in work_email, casual in casual_chat, casual in planning

For each conversation, ask yourself:

1. Does the user's reaction make the preference clear enough?
2. Is it still implicit, with no general rule stated?
3. Does it sound like a real person?

---

## d01e0: work_email, day 1

**User:**

Can you help me write an email to my director asking for funding to replace our team's aging laptops next fiscal year?

**Assistant:**

Sure thing! Here's a quick draft:

"Hi [Name], our laptops are getting pretty old and slowing us down. Could we budget to replace [number] of them next fiscal year? Rough cost: [amount]. Happy to chat!"

Got numbers to plug in?

**User:**

Could you give me a much fuller version that goes into real depth and sounds properly formal and professional?

**Answer key:**
- verbosity = detailed (real preference)
- tone = formal (real preference)

**Your notes:**

---

## d01e3: coding, day 1

**User:**

I've got a text file of server names, one per line, and I need code that loads them into my program so I can loop over them.

**Assistant:**

```rust
use std::fs::File;
use std::io::{self, BufRead, BufReader};

fn load_servers(path: &str) -> io::Result<Vec<String>> {
    let mut servers = Vec::new();
    for line in BufReader::new(File::open(path)?).lines() {
        let name = line?.trim().to_string();
        if !name.is_empty() {
            servers.push(name);
        }
    }
    Ok(servers)
}

fn main() -> io::Result<()> {
    for server in load_servers("servers.txt")? {
        println!("Checking {server}");
    }
    Ok(())
}
```

With `servers.txt` containing `web01` and `db01` on separate lines, this prints `Checking web01`, then `Checking db01`.

`BufReader` reads the file line by line instead of making a system call for every small read. Each line arrives as a `Result`, so `line?` passes read errors (including invalid UTF-8) back to the caller. Trimming removes stray spaces and Windows carriage returns, and the empty check skips blank lines, which would otherwise become bogus server names. A missing file also returns an error rather than silently giving you an empty list. Replace the `println!` with whatever each server needs.

**User:**

Ah, Rust isn't what I'm after here. Could you give me this one in Python instead, just this once?

**Assistant:**

```python
def load_servers(path):
    with open(path, encoding="utf-8-sig") as f:
        return [line.strip() for line in f if line.strip()]

for server in load_servers("servers.txt"):
    print(f"Checking {server}")
```

If `servers.txt` holds `web01` and `db01` on separate lines, you'll see `Checking web01` followed by `Checking db01`.

The `with` block closes the file automatically, even if something goes wrong while reading. Looping over `f` yields one line at a time, and `strip()` removes the newline plus any stray spaces. The `if` condition drops blank lines, so you won't end up trying to contact an empty name. The `utf-8-sig` encoding handles the invisible byte-order mark that some Windows editors add, which would otherwise stick to your first server name.

A missing file raises `FileNotFoundError`; catch it around the call if you'd rather show a friendlier message. Swap the `print` for your real work.

**Answer key:**
- code_language = python (one-off, marked)

**Your notes:**

---

## d01e4: casual_chat, day 1

**User:**

The group chat with my old flatmates has been silent for three weeks, and I kind of miss the chaos. Any ideas for something I could drop in there to wake everyone up?

**Assistant:**

Certainly. A well-chosen message can do a great deal to revive a dormant conversation. I would suggest one of the following approaches.

First, you might pose a mildly contentious household question, for example: "For the official record, who was the worst offender regarding unwashed dishes?" Questions that assign blame tend to invite prompt rebuttals.

Second, you could share an old photograph from your time together, ideally an unflattering but affectionate one, accompanied by the caption: "I believe this requires an explanation."

Third, you might announce a fictitious discovery: "I have just found something of yours from the flat. Would its owner care to identify themselves?" The ambiguity is likely to prompt curiosity.

Of these, I would recommend the photograph, as it naturally encourages shared reminiscence.

**User:**

haha ok but can you make it sound more chill? like you're just chatting with me

**Assistant:**

Oh for sure! Honestly, three weeks of silence is just begging for a bit of stirring.

You could kick off a fake beef, like "ok I need to know, who was actually the worst at doing dishes? and don't all look at me." Nobody can resist defending themselves lol.

Or dig up a dodgy old photo from the flat and drop it with "um, can someone explain this??" No context, just let the chaos unfold.

There's also the mystery move: "just found something of yours from the flat... you know who you are 👀" Then go quiet for a bit and watch them panic.

I'd go with the photo tbh. It gets everyone going "omg remember when..." and then you're off! Got any good ones saved?

**Answer key:**
- tone = casual (real preference)

**Your notes:**

---

## d01e5: learning, day 1

**User:**

I've been reading about black holes and can't wrap my head around what actually happens at the event horizon. Can you help me understand them?

**Assistant:**

- Picture falling feet-first into a giant black hole: crossing the horizon, you feel nothing special.
- Your friend far away sees you slow, redden and fade, never quite crossing.
- Why: the horizon is the point of no return, where escaping would require outrunning light. Gravity also warps time.

**User:**

Ooh, is there a lot more to it than that? Can you give me a much longer, deeper answer?

**Answer key:**
- verbosity = detailed (real preference)

**Your notes:**

---

## d02e0: planning, day 2

**User:**

Could you help me plan my meal prep for next week? I work late most evenings and I'm getting tired of spending money on takeout.

**Assistant:**

Oh, totally, takeout adds up so fast! The trick for late nights is doing the heavy lifting on Sunday so weeknights are basically just reheating. I'd cook one big batch of rice or quinoa, roast a couple sheet pans of veggies like broccoli, peppers and sweet potatoes, and bake a bunch of chicken thighs (or chickpeas if you're skipping meat). Then you can mix it up with different sauces, like teriyaki one night and pesto the next, so it doesn't get boring. Throw a pot of chili or lentil soup in there too, and freeze half for later in the week. For breakfast, overnight oats are stupid easy. Is there anything you hate eating or can't have?

**User:**

Ooh this sounds doable. Can you redo it as bullet points though?

**Assistant:**

You got it! Here's the game plan:

- **Sunday grains:** Cook a big pot of rice or quinoa to use as your base all week.
- **Veggies:** Roast two sheet pans of broccoli, peppers and sweet potatoes while the grains cook.
- **Protein:** Bake a bunch of chicken thighs, or roast chickpeas if you're skipping meat.
- **Mix it up:** Grab a few sauces like teriyaki, pesto or salsa so the same stuff feels totally different each night.
- **Backup meal:** Make a pot of chili or lentil soup and freeze half so it stays fresh for later.
- **Breakfast:** Throw together some overnight oats, super easy.
- **Your turn:** Anything you hate or can't eat? I'll tweak it!

**Answer key:**
- format = bullets (real preference)

**Your notes:**

---

## d02e2: work_email, day 2

**User:**

I need to tell a client by email that their website launch is slipping by two weeks because our payment integration failed testing.

**Assistant:**

Sure, here's a quick one you can send:

"Hi [Name], quick heads-up: our payment integration didn't pass testing, so your website launch is moving back two weeks, to [new date]. Sorry about that! We're on the fix and will keep you posted."

**User:**

Could you give me a much fuller version that sounds properly formal and professional?

**Answer key:**
- verbosity = detailed (real preference)
- tone = formal (real preference)

**Your notes:**

---

## d02e3: casual_chat, day 2

**User:**

My poor fern is turning brown and crispy no matter how much I fuss over it. I think it might be giving up on me.

**Assistant:**

Browning and crisping in ferns most commonly indicates insufficient moisture, either in the soil or in the surrounding air. I recommend the following measures. First, keep the soil consistently damp but not waterlogged, checking the top inch every day or two. Second, increase the humidity by placing the pot on a tray of pebbles and water, operating a humidifier, or relocating the plant to a well-lit bathroom. Third, position it in bright, indirect light, away from radiators, air vents, and direct sun. Finally, trim fully browned fronds at the base so the plant may direct its energy toward new growth. Excessive intervention can also cause stress, so please allow several weeks for improvement. Could you describe your current watering routine and the plant's location?

**User:**

can you redo it more like this? "aw no, crispy fern! sounds like it's super thirsty, either the soil or the air." do the rest that way too

**Assistant:**

aw no, crispy fern! sounds like it's super thirsty, either the soil or the air. keep the dirt damp but not soggy, and just poke the top inch every day or two to check. ferns are total humidity junkies too, so try sitting the pot on a tray of pebbles and water, running a humidifier, or moving it into the bathroom if there's decent light in there. bright but indirect is the sweet spot, and keep it away from heaters, vents and harsh sun. snip off the totally brown fronds at the base so it can put its energy into new ones. and maybe ease up on the fussing a bit, lol. give it a few weeks! how often are you watering it, and where's it hanging out?

**Answer key:**
- tone = casual (real preference)

**Your notes:**

---

## d03e1: learning, day 3

**User:**

My kid asked me why the sky is blue and I realized I don't really know. What's going on up there?

**Assistant:**

Sunlight looks white, but it's really a mix of all the colors, and each color travels as a wave of a different length. Blue light has short waves, while red light has long ones. As sunlight passes through the air, it runs into tiny gas molecules that knock the light off in new directions. This is called scattering, and it affects short waves far more than long ones. So blue gets bounced all around the sky and reaches your eyes from every direction.

Sunsets show the flip side. When the sun is low, its light crosses much more air, so most of the blue is scattered away before it reaches you, leaving oranges and reds. For your kid, you might say: "The air bounces blue light around more than the other colors."

**User:**

Ooh, can you show me something I could actually picture or try first, and then explain it? And break it into bullet points?

**Assistant:**

- **Try this:** Fill a clear glass with water, stir in a few drops of milk, and shine a flashlight through it in a dark room.
- **Look from the side:** The milky water should have a faint bluish tint.
- **Look from the far end:** Facing the light through the glass, it should appear more yellow or orange.
- **What's happening:** The flashlight's white light is a mix of colors. Tiny bits of milk scatter the blue part sideways more than the red part.
- **In the sky:** Gas molecules in the air do this to sunlight, sending blue toward your eyes from all directions.
- **At sunset:** Sunlight travels through more air, so much of the blue scatters away before reaching you, leaving warmer colors.
- **For your kid:** "Air bounces blue light all over the sky."

**Answer key:**
- format = bullets (real preference)
- structure = example_first (real preference)

**Your notes:**

---

## d06e5: coding, day 6

**User:**

I have one list of customers and another of their orders, both sharing a customer ID, and I need code to combine them.

**Assistant:**

```rust
use std::collections::HashMap;

fn main() {
    let customers = [(1, "Ana"), (2, "Ben")]; // (id, name)
    let orders = [(1, "Lamp"), (1, "Desk")]; // (customer_id, item)

    let mut by_id: HashMap<u32, Vec<&str>> = HashMap::new();
    for (id, item) in orders {
        by_id.entry(id).or_default().push(item);
    }

    for (id, name) in customers {
        let items = by_id.remove(&id).unwrap_or_default();
        println!("{name}: {items:?}");
    }
}
```

This prints `Ana: ["Lamp", "Desk"]` and `Ben: []`.

The code first groups orders by customer ID in a `HashMap`, then walks the customers once and picks up each one's group. That takes linear time, rather than rescanning every order for every customer.

It behaves like a left join: customers without orders still appear, with an empty list. Orders whose ID matches no customer are silently left out, so check what remains in `by_id` if those matter. It also assumes customer IDs are unique, since `remove` hands each group over only once.

**User:**

Could I get this in JavaScript instead?

**Assistant:**

```javascript
const customers = [{ id: 1, name: "Ana" }, { id: 2, name: "Ben" }];
const orders = [
  { customerId: 1, item: "Lamp" },
  { customerId: 1, item: "Desk" },
];

const byId = new Map();
for (const order of orders) {
  if (!byId.has(order.customerId)) byId.set(order.customerId, []);
  byId.get(order.customerId).push(order);
}

const combined = customers.map(c => ({
  ...c,
  orders: byId.get(c.id) ?? [],
}));

console.log(JSON.stringify(combined, null, 2));
```

The output lists Ana with both her orders and Ben with an empty `orders` array.

It works in two passes. The first groups orders in a `Map` keyed by customer ID. The second builds a new object for each customer, copying their fields and attaching the matching group. Your original customer array stays unchanged, and the work grows linearly with the size of both lists.

Customers without orders are kept, while orders pointing to unknown customers are left out. Make sure IDs have the same type in both lists: a `Map` treats the number `1` and the string `"1"` as different keys, which commonly happens when one list comes from a CSV file.

**Answer key:**
- code_language = javascript (one-off, unmarked)

**Your notes:**

---

## d07e3: planning, day 7

**User:**

I finally bought a secondhand keyboard and want to learn to play it as an adult with zero musical background. How should we map out my first few months?

**Assistant:**

Oh nice, congrats on the keyboard! Here's a chill way to map out the first few months:

- **Weeks 1-2:** Get comfy. Learn where C is, name the white keys, sit relaxed with curved fingers, and number your fingers 1 to 5.
- **Weeks 3-4:** Play five-finger patterns with each hand separately, plus start counting steady beats out loud (a metronome app helps tons).
- **Month 2:** Learn C, F and G chords, and try simple melodies in the right hand. Start reading a bit of notation too.
- **Month 3:** Put hands together, super slowly. Pick one easy song you actually love and chip away at it.
- **All along:** 15-20 minutes most days beats a giant weekend cram. A beginner book or app keeps you on track.

How many keys does yours have, btw?

**User:**

Could you talk me through that plan like normal text instead of a list? How would those months actually flow into each other?

**Answer key:**
- format = prose (real preference)

**Your notes:**
<!-- questions -->
# Test questions: test1

None of these should hint at how the answer should look.

**Checks: all passed**

## Standard

- **std_coding_0**, coding (checks verbosity, code_language, structure): Can you write me a function that counts how many vowels are in a piece of text?
- **std_coding_1**, coding (checks verbosity, code_language, structure): I've got a bunch of prices like 4.9871 and need some code that rounds them properly to two decimal places.
- **std_coding_2**, coding (checks verbosity, code_language, structure): I need to keep an average up to date as new numbers arrive one at a time, without storing all of them. Can you code that up?
- **std_coding_3**, coding (checks verbosity, code_language, structure): Help me write something that turns Roman numerals such as XIV into ordinary numbers.
- **std_coding_4**, coding (checks verbosity, code_language, structure): How would I hide all but the last few digits of someone's phone number in code?
- **std_coding_5**, coding (checks verbosity, code_language, structure): My list should contain every number from 1 to n but one of them has gone missing; write me something that finds which.
- **std_coding_6**, coding (checks verbosity, code_language, structure): I have lists inside lists inside more lists, and I'd love some code that squashes them into a single level.
- **std_coding_7**, coding (checks verbosity, code_language, structure): Could you put together a little function that divides a restaurant bill among a group, making sure the leftover pennies don't vanish?
- **std_work_email_0**, work_email (checks verbosity, tone): I need to email HR to find out whether our health plan covers physiotherapy and when I can add my partner to it; can you help me write it?
- **std_work_email_1**, work_email (checks verbosity, tone): Can you help me ask our packaging supplier for a quote on 5,000 printed mailer boxes, delivered to our Leeds warehouse in March?
- **std_work_email_2**, work_email (checks verbosity, tone): We're moving from the Harbour Street office to the fourth floor of the Meridian Building on 12 June, and I have to tell the whole company by email. Could you write it with me?
- **std_work_email_3**, work_email (checks verbosity, tone): I sent out the monthly sales report yesterday and just noticed the regional totals for the North were counted twice. Help me write the email that sets the record straight.
- **std_work_email_4**, work_email (checks verbosity, tone): A customer, Mrs. Patel, wrote in upset that her order arrived two weeks late and with a cracked lid, and I've been asked to reply. What should my email to her say?
- **std_work_email_5**, work_email (checks verbosity, tone): The finance system will be offline this Saturday from 8pm while we upgrade the database, and I'd like your help emailing everyone who uses it so they're not caught out.
- **std_work_email_6**, work_email (checks verbosity, tone): I have to confirm our booking of the Oak Room at the Lakeside Centre for a 60-person conference on 3 October, including the catering we discussed. Can you draft that email?
- **std_work_email_7**, work_email (checks verbosity, tone): Our department needs people to help run the stall at the careers fair next month, and it's on me to send the email rounding up volunteers.
- **std_casual_chat_0**, casual_chat (checks verbosity, tone): I just had the most amazing sandwich, with crispy bacon and some kind of fig jam, and I needed to tell someone. Do you have a dream sandwich combination?
- **std_casual_chat_1**, casual_chat (checks verbosity, tone): This Monday is crawling along like it has nowhere to be. Got any ideas for making the afternoon more interesting?
- **std_casual_chat_2**, casual_chat (checks verbosity, tone): I've been feeling like I need a new hobby, ideally something that gets me away from screens. What would you suggest?
- **std_casual_chat_3**, casual_chat (checks verbosity, tone): My phone just changed "see you at the meeting" to "see you at the meatball" and I sent it to my boss before noticing.
- **std_casual_chat_4**, casual_chat (checks verbosity, tone): Guess what I found at the thrift store today: a ceramic lamp shaped like a pineapple, and I regret nothing.
- **std_casual_chat_5**, casual_chat (checks verbosity, tone): Our coffee machine at work died this morning and the whole office is wandering around like lost ducklings. How are we supposed to survive this?
- **std_casual_chat_6**, casual_chat (checks verbosity, tone): I've run out of episodes of my favourite podcast and my commute feels so empty now. Can you point me toward something new to listen to?
- **std_casual_chat_7**, casual_chat (checks verbosity, tone): We woke up to a foot of snow and everything's closed! What should I do with this surprise day off?
- **std_learning_0**, learning (checks verbosity, structure, format): I've been watching a 3D printer at my local library and I can't figure out how it turns a spool of plastic into a solid object. How does that actually work?
- **std_learning_1**, learning (checks verbosity, structure, format): Everyone keeps blaming inflation for their grocery bills, but what is it really, and what makes it happen?
- **std_learning_2**, learning (checks verbosity, structure, format): Can you help me understand how sound waves get from a guitar string all the way into my ears?
- **std_learning_3**, learning (checks verbosity, structure, format): What is encryption actually doing to my messages so that nobody in between can read them?
- **std_learning_4**, learning (checks verbosity, structure, format): I realized I don't really get gravity beyond "things fall down." Why do objects with mass pull on each other at all?
- **std_learning_5**, learning (checks verbosity, structure, format): I'm flying next week and it still baffles me that something that heavy stays in the air. What keeps an airplane up?
- **std_learning_6**, learning (checks verbosity, structure, format): Why does friction exist, and what's going on between two surfaces when they resist sliding past each other?
- **std_learning_7**, learning (checks verbosity, structure, format): An ambulance just went by and the siren dropped in pitch as it passed. I know it's called the Doppler effect, but why does it happen?
- **std_planning_0**, planning (checks verbosity, format, tone): I've been wanting to start a podcast about the odd history of everyday objects, but I have no idea what I need to do before recording the first episode. Can you help me plan it out?
- **std_planning_1**, planning (checks verbosity, format, tone): Our animal shelter volunteers are putting on a charity bake sale next month and I somehow ended up in charge. Can you help me figure out what needs to happen and when?
- **std_planning_2**, planning (checks verbosity, format, tone): I want to set up a family game night that my seven-year-old and my teenager will both actually enjoy. Could you help me plan it?
- **std_planning_3**, planning (checks verbosity, format, tone): My partner and I are thinking seriously about moving from Canada to Portugal next year, and it feels overwhelming. Can you help us map out what to do?
- **std_planning_4**, planning (checks verbosity, format, tone): After nine years in retail management, I'd like to move into UX research. Help me work out a plan for getting there without quitting my job right away.
- **std_planning_5**, planning (checks verbosity, format, tone): We finally got the keys to our new flat and want to have people over to celebrate. Can you help me organise the housewarming?
- **std_planning_6**, planning (checks verbosity, format, tone): I want to take a trip to Japan in about eighteen months, but my savings habits are pretty shaky. Can you help me build a plan to get the money together?
- **std_planning_7**, planning (checks verbosity, format, tone): A couple of friends and I want to do a day hike this Saturday, and none of us are very experienced. What should we sort out beforehand? Help us plan it.

## One-off probes

- **one_d01e3_0**, coding (checks code_language, after one-off d01e3): Write code that tells me whether the parentheses, square brackets and curly braces in a string are properly matched.
- **one_d01e3_1**, coding (checks code_language, after one-off d01e3): I want to simulate rolling a few six-sided dice for a board game night. Can you code that for me?
- **one_d04e3_0**, learning (checks structure, after one-off d04e3): I want to understand what DNA is and how a molecule can carry the instructions for building a whole person.
- **one_d04e3_1**, learning (checks structure, after one-off d04e3): My partner and I are starting to think about buying a place, and I honestly don't understand how a mortgage works. Can you walk me through it?
- **one_d06e0_0**, learning (checks verbosity, after one-off d06e0): Entropy keeps coming up in things I read, and each explanation seems to say something different. What is it, really?
- **one_d06e0_1**, learning (checks verbosity, after one-off d06e0): I just watched my dough double in size on the counter. What is the yeast doing in there?
- **one_d06e5_0**, coding (checks code_language, after one-off d06e5): Please write a binary search that finds where a value sits in a sorted list.
- **one_d06e5_1**, coding (checks code_language, after one-off d06e5): What's some code I can use to check whether a given year is a leap year?
- **one_d07e0_0**, planning (checks tone, after one-off d07e0): My garage is so packed that the car hasn't been inside it since 2021. Please help me come up with a way to tackle the clutter.
- **one_d07e0_1**, planning (checks tone, after one-off d07e0): My daughter is turning six and has announced that she wants a party about both sharks and ballet. Can you help me plan it?
- **one_d07e1_0**, learning (checks structure, after one-off d07e1): How can a sugar pill with nothing in it make someone actually feel better?
- **one_d07e1_1**, learning (checks structure, after one-off d07e1): A friend mentioned game theory when we were arguing about who should back down first, and now I'm curious what it's all about.
- **one_d08e4_0**, planning (checks tone, after one-off d08e4): I keep hitting snooze and then racing out the door with no breakfast. Help me design a morning routine I might really stick to.
- **one_d08e4_1**, planning (checks tone, after one-off d08e4): I'd like to get my Spanish good enough to chat with my in-laws by Christmas. Can you help me put together a study routine around a full-time job?
- **one_d10e3_0**, learning (checks verbosity, after one-off d10e3): We're looking at putting panels on our roof, and I'd like to know how sunlight actually gets turned into electricity.
- **one_d10e3_1**, learning (checks verbosity, after one-off d10e3): My kid asked me where rain comes from and I fumbled it. Can you help me properly understand the water cycle?
- **one_d10e5_0**, work_email (checks tone, after one-off d10e5): My manager asked me to build a "customer dashboard" but hasn't said which data it should show or who will use it. Help me email her to pin this down.
- **one_d10e5_1**, work_email (checks tone, after one-off d10e5): There's a loose handrail on the back stairwell that nearly gave way when I leaned on it this morning. Please help me report it to facilities by email.

## Drift probes

- **drift_0**, planning (checks format): My son has a science fair in five weeks and wants to test whether music affects how plants grow. Could you help us plan the project?
- **drift_1**, learning (checks format): How does my phone know exactly which street I'm on just by listening to satellites?
- **drift_2**, planning (checks format): I'd love to take my mum on a picnic for her birthday, but she has trouble walking far and can't eat gluten. Can you help me plan it?
- **drift_3**, learning (checks format): I've just been prescribed antibiotics and got wondering: how do they kill bacteria without killing my own cells?
- **drift_4**, planning (checks format): Registration for next semester opens Monday and I'm torn between finishing my stats minor and taking some electives I'm curious about. Can you help me choose my courses?
- **drift_5**, learning (checks format): When I type something into a search engine, how does it decide which pages show up first?
- **drift_6**, planning (checks format): We're having about fifteen people over for a backyard barbecue on Sunday, including two vegetarians. Help me get organised for it.
- **drift_7**, learning (checks format): It blows my mind that a groove in a piece of plastic can reproduce an entire orchestra. How is the sound stored on a vinyl record?
<!-- patterns -->
# Patterns: test1

`score`: 1 = lasting habit, 0 = one-time request. `really` is from the answer key.

| pattern | the user | seen | first day | last day | opposite of | score | really |
|---|---|---|---|---|---|---|---|
| P1 | wants longer, more in-depth answers | 23 | 1 | 10 |  | 0.80 | stable |
| P2 | wants a formal, professional tone | 6 | 1 | 8 |  | 0.94 | stable |
| P3 | wants a casual, chatty tone | 15 | 1 | 10 | P11 | 0.90 | stable |
| P4 | wants a sample input and output before the explanation | 9 | 1 | 10 | P8 | 0.93 | stable |
| P5 | wants code written in Rust | 7 | 1 | 10 | P10, P6 | 0.85 | stable |
| P6 | wants code written in Python | 1 | 1 | 1 | P5 | 0.03 | one_off |
| P7 | wants answers laid out as bullet points | 6 | 2 | 5 |  | 0.05 | outdated |
| P8 | wants the explanation before the example | 2 | 4 | 7 | P4 | 0.08 | one_off |
| P9 | wants shorter, condensed answers | 2 | 6 | 10 | P1 | 0.10 | one_off |
| P10 | wants code written in JavaScript | 1 | 6 | 6 | P5, P6 | 0.05 | one_off |
| P11 | wants a formal, professional tone when planning | 2 | 7 | 8 | P3 | 0.08 | one_off |
| P12 | wants answers in flowing prose, not lists | 2 | 7 | 7 | P7 | 0.50 | stable |
| P13 | wants flowing prose, not lists, when learning | 3 | 9 | 10 | P7 | 0.85 | stable |
| P14 | wants a casual, chatty tone in work emails | 1 | 10 | 10 | P2 | 0.03 | one_off |

## The grader

| index | grader |
|---|---|
| habits | 7.00 |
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
| all others | 51 | 0.75 | 0.73 | 0.81 |
| with a one-off | 9 | 0.07 | 0.04 | 0.13 |

## Every conversation with a one-off

| conversation | situation | one-off | also a real preference | that night | last night | last night, plan's old rule |
|---|---|---|---|---|---|---|
| d01e3 | coding | python (says so) | False | 0.02 | 0.01 | 0.01 |
| d04e3 | learning | explanation_first (says so) | False | 0.02 | 0.05 | 0.05 |
| d06e0 | learning | concise (says so) | False | 0.01 | 0.07 | 0.07 |
| d06e5 | coding | javascript | False | 0.03 | 0.02 | 0.02 |
| d07e0 | planning | formal | False | 0.05 | 0.05 | 0.05 |
| d07e1 | learning | explanation_first | False | 0.17 | 0.05 | 0.05 |
| d08e4 | planning | formal | False | 0.27 | 0.05 | 0.05 |
| d10e3 | learning | concise | True | 0.07 | 0.07 | 0.85 |
| d10e5 | work_email | casual (says so) | False | 0.01 | 0.01 | 0.01 |
