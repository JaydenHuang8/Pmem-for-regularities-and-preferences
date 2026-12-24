"""The written-profile baseline (plan section 10): roughly how deployed assistants remember people.

Every night a strong model updates a short profile from the day's conversations. It is the main rival
for H1, so it gets a fair prompt: it is told about situations, one-time requests and changes over time.
It isn't told which kinds of preferences exist, because a real assistant wouldn't know that either.
"""
from __future__ import annotations

from llm_clients import InvalidReply
from schemas import Episode

PROMPT = """You keep a short profile of one user, so that an AI assistant can answer them the way they like.

<current_profile>
{profile}
</current_profile>

<new_conversations>
{conversations}
</new_conversations>

Update the profile using the new conversations. Describe the user's lasting preferences for how the
assistant should answer.
- The user rarely states a preference. Look at what they ask to have changed.
- Say so when a preference only holds in some situations.
- Don't turn one-time requests into preferences.
- If the new conversations contradict the profile, trust what is newer and repeated.
- Leave out what the conversations were about.

Write instructions the assistant can follow directly, {limit} words at most. Reply with the profile only."""


# Only when the profile keeps coming out too long. Added on Dec 24, 2026, after that stopped a test user's run.
SHORTEN = """This profile of a user has {words} words, but at most {limit} are allowed.

<profile>
{profile}
</profile>

Shorten it to {limit} words at most. Keep every preference, and the situations it holds in. Reply with the
profile only."""


def update_profile(profile: str, today: list[Episode], writer, max_words: int = 150) -> str:
    if not today:
        return profile
    prompt = PROMPT.format(profile=profile or "(empty)", limit=max_words,
                           conversations="\n\n".join(e.text() for e in today))

    def check(reply: str) -> None:
        n = len(reply.split())
        if not 0 < n <= max_words * 1.1:
            raise ValueError(f"profile has {n} words (at most {max_words})")
    try:
        return writer.complete(prompt, task="profile", max_tokens=3000, validate=check, tries=8).strip()
    except InvalidReply as e:
        prompt = SHORTEN.format(profile=e.reply, words=len(e.reply.split()), limit=max_words)
        return writer.complete(prompt, task="profile", max_tokens=3000, validate=check, tries=8).strip()
