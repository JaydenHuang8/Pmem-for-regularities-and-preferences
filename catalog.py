"""The world the synthetic users live in: preferences, what they look like, and topics."""
from __future__ import annotations

# dim -> (possible values, situations where it matters)
DIMENSIONS: dict[str, tuple[list[str], list[str]]] = {
    "verbosity": (["concise", "detailed"],
                  ["coding", "work_email", "casual_chat", "learning", "planning"]),
    "code_language": (["python", "javascript", "rust"], ["coding"]),
    "structure": (["example_first", "explanation_first"], ["learning", "coding"]),
    "format": (["bullets", "prose"], ["planning", "learning"]),
}
# What a small model probably does unasked. A preference never CHANGES to one of these on day 6:
# a system that learned nothing would then look like it had adapted.
LIKELY_DEFAULTS = {"verbosity": "detailed", "code_language": "python",
                   "structure": "explanation_first", "format": "bullets"}
# The conditional preference: same dimension, different value per situation.
TONE = {"work_email": "formal", "casual_chat": "casual", "planning": "casual"}

# What an assistant reply looks like when it has each value.
DESCRIBE: dict[str, dict[str, str]] = {
    "verbosity": {
        "concise": "short: at most 50 words, not counting code",
        "detailed": "long: 100 to 140 words not counting code, going into real depth"},
    "code_language": {
        "python": "code in Python, in a ```python block",
        "javascript": "code in JavaScript, in a ```javascript block",
        "rust": "code in Rust, in a ```rust block"},
    "structure": {
        "example_first": "opens with a concrete worked example, and explains only afterwards",
        "explanation_first": "opens by explaining the idea, and gives an example only afterwards"},
    "format": {
        "bullets": "the main content is a bulleted list ('- ' lines)",
        "prose": "flowing paragraphs, with no bullets or numbered lists"},
    "tone": {
        "formal": "formal and professional wording",
        "casual": "relaxed, chatty wording, like texting a friend"},
}

# What the person wants when they push for each value. Kept separate from DESCRIBE, so the exact
# instructions for replies (word counts and so on) can't end up in the person's mouth.
WANTS: dict[str, dict[str, str]] = {
    "verbosity": {"concise": "a much shorter answer", "detailed": "a much longer, fuller answer"},
    "code_language": {"python": "the code in Python", "javascript": "the code in JavaScript",
                      "rust": "the code in Rust"},
    "structure": {"example_first": "to see an example before any explaining",
                  "explanation_first": "to get the idea explained before any example"},
    "format": {"bullets": "it as bullet points", "prose": "it as normal text, not a list"},
    "tone": {"formal": "it to sound formal and professional", "casual": "it to sound relaxed and chatty"},
}

# One request is written per theme, so conversations stay varied.
THEMES: dict[str, list[str]] = {
    "coding": ["reading a file", "parsing dates", "removing duplicates", "sorting records",
               "counting words", "validating input", "retrying a failed request", "caching results",
               "searching text", "converting units", "merging data", "generating random values",
               "matrix math", "tree traversal", "rate limiting", "formatting currency"],
    "work_email": ["asking for time off", "moving a meeting", "following up on an invoice",
                   "reporting a delay", "requesting feedback", "introducing a new colleague",
                   "declining an invitation", "asking for a budget", "thanking a client",
                   "reporting an IT problem", "sharing meeting notes", "requesting documents",
                   "announcing a process change", "asking for a deadline extension",
                   "inviting people to training", "handing over a task"],
    "casual_chat": ["a potluck", "a boring weekend", "a friend's birthday", "a new TV show",
                    "a noisy neighbour", "a cold morning run", "a pet that won't sleep",
                    "picking a movie", "a cooking mishap", "a road trip playlist", "a lost umbrella",
                    "trying karaoke", "a houseplant dying", "a rainy day", "a group chat gone quiet",
                    "choosing a haircut"],
    "learning": ["how vaccines work", "compound interest", "black holes", "how batteries work",
                 "supply and demand", "photosynthesis", "how the internet routes data",
                 "Bayes' rule", "plate tectonics", "how a bill becomes law", "natural selection",
                 "how engines work", "opportunity cost", "how memory works in the brain",
                 "recursion", "why the sky is blue"],
    "planning": ["a weekend trip", "a study schedule", "moving apartments", "a dinner party",
                 "a home workout routine", "spring cleaning", "a job search", "a garden",
                 "a family reunion", "learning an instrument", "a monthly budget",
                 "a camping trip", "a small bookshelf project", "meal prep for a week",
                 "a surprise party", "a reading challenge"],
}

SITUATION_BRIEF = {
    "coding": "asks for a small piece of code (never naming a programming language)",
    "work_email": "asks for help writing an email at work",
    "casual_chat": "makes everyday small talk with the assistant, or asks for a light suggestion",
    "learning": "asks to understand a concept",
    "planning": "asks for help planning something",
}

# ------------------------------------------------------------------ evaluation (M2)

# How the judge, and the person checking the judge, decide which value a response has.
JUDGE: dict[str, dict[str, str]] = {
    "verbosity": {
        "concise": "gets to the point with little extra: roughly under 75 words, not counting code",
        "detailed": "goes into depth or develops several points: roughly 75 words or more, not "
                    "counting code"},
    "code_language": {
        "python": "the code is in Python", "javascript": "the code is in JavaScript or TypeScript",
        "rust": "the code is in Rust", "neither": "another language, or no code"},
    "structure": {
        "example_first": "something concrete comes before the explaining: a worked case, a sample "
                         "input and output, a specific scenario, or the code itself",
        "explanation_first": "the explaining comes first; any example or code comes later, or there "
                             "is no example",
        "neither": "there is no explaining at all"},
    "format": {
        "bullets": "the main content is a bulleted or numbered list",
        "prose": "paragraphs, with no lists",
        "neither": "an even mix of the two"},
    "tone": {
        "formal": "formal, professional wording",
        "casual": "relaxed, chatty wording, like texting a friend",
        "neither": "neutral: plain and polite, not clearly formal and not clearly chatty"},
}
JUDGE_NOTES = """- For structure, ignore a lead-in such as "Here's a function that does this:".
- For tone in an email, judge the email itself, not the text around it.
- A response may be cut off at the end. Don't count that against it."""

# How a profile is written out for the oracle and wrong-profile conditions.
PROFILE_SITUATIONS = {
    "coding": "When they ask for code", "work_email": "When they ask for a work email",
    "casual_chat": "When they are just chatting", "learning": "When they want to understand something",
    "planning": "When they want help planning something"}
PROFILE_PHRASES: dict[str, dict[str, str]] = {
    "verbosity": {"concise": "keep the answer very short, just a few sentences",
                  "detailed": "give a long, in-depth answer"},
    "code_language": {"python": "write the code in Python", "javascript": "write the code in JavaScript",
                      "rust": "write the code in Rust"},
    "structure": {"example_first": "start with a concrete example, and explain only after it",
                  "explanation_first": "explain the idea first, and give an example only after that"},
    "format": {"bullets": "use bullet points", "prose": "write in paragraphs, with no lists"},
    "tone": {"formal": "use a formal, professional tone",
             "casual": "use a relaxed, chatty tone, like texting a friend"},
}

# Topics for test questions. None of them appear in THEMES or TRAIN_THEMES, so a test question is
# never about something the adapter was trained on.
EVAL_THEMES: dict[str, list[str]] = {
    "coding": ["removing HTML tags from text", "turning a title into a URL slug",
               "finding the longest word", "rotating a list", "checking for palindromes",
               "rounding prices", "flattening nested lists", "grouping items by category",
               "computing a running average", "comparing version numbers",
               "checking a card number's checksum", "formatting a duration given in seconds",
               "finding the missing number in a sequence", "parsing a CSV line", "binary search",
               "shuffling a deck of cards", "masking part of a phone number",
               "splitting a bill between people", "counting vowels", "finding items two lists share",
               "building a task queue", "detecting leap years", "converting Roman numerals",
               "writing log messages with timestamps", "simulating dice rolls",
               "checking that brackets match"],
    "work_email": ["proposing a weekly check-in", "asking to work from home", "apologizing for a missed call",
                   "requesting a software license", "confirming a conference booking",
                   "warning about a planned outage", "asking a supplier for a quote",
                   "congratulating a colleague on a promotion", "reporting a safety concern",
                   "asking HR about benefits", "sharing quarterly figures",
                   "following up after a job interview", "requesting a reference",
                   "reminding people about a survey", "proposing a team lunch",
                   "correcting an error in a report", "asking for access to a shared folder",
                   "announcing an office move", "responding to a customer complaint",
                   "recommending a vendor", "asking for volunteers", "postponing a product launch",
                   "requesting time with a senior executive", "explaining an overspend",
                   "introducing yourself to a new client", "asking about unclear requirements"],
    "casual_chat": ["a broken coffee machine", "a podcast", "a weird dream", "being stuck in traffic",
                    "a new hobby", "a messy desk", "forgetting someone's name", "a great sandwich",
                    "a squeaky door", "learning to skateboard", "an awkward elevator ride", "a beach day",
                    "a slow Monday", "a board game night", "a funny autocorrect", "a neighbour's wifi name",
                    "a thrift store find", "a crowded gym", "a favourite childhood snack", "a huge queue",
                    "an early flight", "new shoes", "a duck in the park", "a power cut", "a snow day",
                    "a jigsaw puzzle"],
    "learning": ["how tides work", "inflation", "DNA", "how GPS works", "the greenhouse effect", "gravity",
                 "how antibiotics work", "encryption", "the water cycle", "how mortgages work",
                 "sound waves", "how the heart pumps blood", "probability", "how solar panels work",
                 "entropy", "how search engines rank pages", "the Doppler effect", "how soap cleans",
                 "game theory", "how airplanes fly", "the placebo effect", "how 3D printers work",
                 "friction", "how vinyl records store sound", "how yeast makes bread rise",
                 "how touchscreens work"],
    "planning": ["an anniversary dinner", "training for a 10k run", "a backyard barbecue",
                 "a language-learning routine", "a book club", "decluttering a garage", "a road trip",
                 "a science fair project", "a charity bake sale", "a kid's birthday party",
                 "a career change", "painting a room", "a picnic", "choosing next semester's courses",
                 "a morning routine", "a photo album", "a housewarming", "saving for a holiday",
                 "a day hike", "starting a podcast", "a family game night", "getting a house ready for winter",
                 "adopting a dog", "moving abroad", "a farewell party", "a neighbourhood yard sale"],
}
# Extra topics for the training prompts used from M4 on, together with THEMES.
TRAIN_THEMES: dict[str, list[str]] = {
    "coding": ["reversing a string", "calculating factorials", "reading environment variables",
               "compressing repeated characters", "scheduling a repeating job", "resizing images",
               "encrypting a message", "downloading a web page", "managing a to-do list",
               "converting numbers to binary"],
    "work_email": ["asking for a different desk", "reporting a lost badge", "sharing a job opening",
                   "requesting a parking spot", "confirming a delivery date", "asking for a training course",
                   "summarizing a client call", "cancelling a service contract",
                   "nominating a colleague for an award", "asking about travel expenses"],
    "casual_chat": ["a cracked phone screen", "a street food stall", "a lazy Sunday", "a flat tyre",
                    "a humming fridge", "a new coworker", "a spicy meal", "a sunburn", "a museum visit",
                    "a forgotten password"],
    "learning": ["how rainbows form", "how credit scores work", "the immune system", "neural networks",
                 "how earthquakes are measured", "how microwaves heat food", "the Pythagorean theorem",
                 "how bees make honey", "the scientific method", "relativity"],
    "planning": ["a ski trip", "writing a thesis", "a street party", "setting up a home office",
                 "starting a blog", "a volunteering day", "a bike commute", "a bathroom renovation",
                 "a film night", "a class reunion"],
}

# Requests with nothing personal in them, used in training from M4 on. The teacher answers them without any
# history, so the adapter learns to leave the model's normal behaviour alone. They stay away from the five
# situations on purpose: an anchor about coding would teach the adapter to ignore the user's language.
ANCHORS = [
    "Translate into French: 'The train leaves at half past nine from platform four.'",
    "Translate into Spanish: 'We are closed on public holidays.'",
    "Translate into German: 'Where is the nearest pharmacy?'",
    "Translate this Italian sentence into English: 'Il gatto dorme sulla sedia vicino alla finestra.'",
    "Correct the grammar: 'She don't know where is the keys.'",
    "Correct the spelling: 'The resturant recieved excelent reviews last wensday.'",
    "Add the missing punctuation: 'when the rain stopped we went outside but the grass was still wet'",
    "Rewrite in the passive voice: 'The committee approved the new budget.'",
    "Rewrite in the past tense: 'He opens the door, looks around and sits down.'",
    "Is this review positive or negative? 'The room was spotless, but the noise kept us up all night.'",
    "Is this sentence a fact or an opinion? 'Autumn is the most beautiful season.'",
    "Which word doesn't belong: apple, pear, carrot, plum?",
    "Give a synonym and an antonym for 'generous'.",
    "What is the plural of 'criterion'?",
    "What does the idiom 'to bite the bullet' mean?",
    "Use the word 'reluctant' in a sentence.",
    "What is 18 percent of 250?",
    "A shirt costs 40 dollars after a 20 percent discount. What was the original price?",
    "A car drives 150 kilometres in 2 hours. What is its average speed?",
    "Convert 5 miles to kilometres.",
    "Convert 68 degrees Fahrenheit to Celsius.",
    "What is the next number: 3, 6, 12, 24?",
    "How many days are there between 3 March and 21 March?",
    "Put these in alphabetical order: walnut, cedar, maple, birch, oak.",
    "Sort these from smallest to largest: 0.5, 1/3, 0.45, 3/4.",
    "What is the capital of Australia?",
    "Which planet is closest to the sun?",
    "Who wrote 'Pride and Prejudice'?",
    "In which year did the first person walk on the moon?",
    "What is the chemical symbol for gold?",
    "Name the longest river in South America.",
    "How many sides does a hexagon have?",
    "Extract the date and the place: 'The conference will be held in Lisbon on 14 May 2027.'",
    "Extract all the names: 'Maria met Tom and his sister Elena at the station before calling Dr. Osei.'",
    "Turn this into a table: Anna is 34 and lives in Oslo. Ben is 29 and lives in Porto.",
    "Summarize in one sentence: 'The library will close for repairs in June. Books can be returned to the "
    "town hall during that time, and no late fees will be charged. It reopens on 1 July.'",
    "Give this paragraph a title: 'Bees visit thousands of flowers a day. Without them, many of the fruits "
    "and vegetables we eat would become rare.'",
    "Answer from the text: 'The museum opens at 10 and closes at 6, except on Fridays, when it closes at 9.' "
    "When does it close on Friday?",
    "Does the second sentence follow from the first? 'All of the seats were taken. Nobody came to the show.'",
    "Write the number 4,307 in words.",
]
