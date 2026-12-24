"""Canned answers for the generator, so M1 can be tested free and offline."""
from __future__ import annotations

import json
import re

ASK = {
    "verbosity": {"concise": "Way too long, trim it down.", "detailed": "Can you expand on this a lot?"},
    "code_language": {"python": "Can you redo it in Python?", "javascript": "Can you redo it in JavaScript?",
                      "rust": "Can you redo it in Rust?"},
    "structure": {"example_first": "Can you open with the example?",
                  "explanation_first": "Can you explain the idea before the example?"},
    "format": {"bullets": "Turn that into bullet points.", "prose": "Write it as normal paragraphs."},
    "tone": {"formal": "Make it sound more professional.", "casual": "Loosen it up, sounds stiff."},
}


def _reply(looks: dict[str, str]) -> str:
    n = 110 if looks.get("verbosity") == "detailed" else 20
    words = " ".join(["filler"] * n)
    if looks.get("format") == "bullets":
        words = "- filler\n- filler\n- filler\n" + words
    if "code_language" in looks:
        words += f"\n```{looks['code_language']}\nplaceholder\n```"
    return words


def requests(prompt: str) -> str:
    spec = json.loads(re.search(r"<spec>(.*?)</spec>", prompt, re.S)[1])
    ask = {"coding": "Write a function for", "work_email": "Help me write an email about",
           "casual_chat": "What do you think about", "learning": "Help me understand",
           "planning": "Help me plan"}[spec["situation"]]
    return json.dumps([f"{ask} {t}." for t in spec["themes"]])


def conversation(prompt: str) -> str:
    spec = json.loads(re.search(r"<spec>(.*?)</spec>", prompt, re.S)[1])
    followup = " ".join(ASK[d][v] for d, v in spec["followup_asks_for"].items())
    if spec["say_it_is_a_one_time_thing"]:
        followup += " Just this once."
    out = (f"<reply>{_reply(spec['first_reply_looks_like'])}</reply>\n"
           f"<followup>{followup}</followup>")
    if spec["include_revision"]:
        out += f"\n<revision>{_reply(spec['revision_looks_like'])}</revision>"
    return out


def cue_check(prompt: str) -> str:
    dims = json.loads(re.search(r"<options>(.*?)</options>", prompt, re.S)[1])
    last = re.search(r"<last_message>(.*?)</last_message>", prompt, re.S)[1]
    return json.dumps({d: next((v for v, ask in ASK[d].items() if ask in last), "none") for d in dims})


def patterns(prompt: str) -> str:
    """Recognizes the canned follow-ups above."""
    known = dict((text, name) for name, text in re.findall(r"^(P\d+): (.*?) \(seen in", prompt, re.M))
    out, new = [], {}
    for cid, text in re.findall(r'<conversation id="(.*?)">\n(.*?)\n</conversation>', prompt, re.S):
        first = text.lower()
        situation = next((s for s, word in [("coding", "function"), ("work_email", "email"), ("planning", "plan"),
                                            ("learning", "understand")] if word in first), "casual_chat")
        wishes = []
        for dim, values in ASK.items():
            for value, ask in values.items():
                if ask in text:
                    wish = f"wants {dim}={value} in {situation}" if dim == "tone" else f"wants {dim}={value}"
                    name = known.get(wish) or new.setdefault(wish, f"N{len(new) + 1}")
                    once = " Just this once." if "Just this once." in text else ""
                    wishes.append({"quote": ask + once, "pattern": name, "description": wish, "opposite_of": []})
        out.append({"id": cid, "situation": situation, "wishes": wishes})
    return json.dumps({"conversations": out})


def grade(prompt: str) -> str:
    shown = re.search(r"<pattern>(.*?)</pattern>", prompt, re.S)[1]
    return json.dumps({"reason": "stub", "score": 0.1 if "Just this once" in shown else 0.9})


def match(prompt: str) -> str:
    return json.dumps({"match": re.search(r"wants (\w+=\w+)", prompt)[1]})
