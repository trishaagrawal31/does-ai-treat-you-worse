"""Asks the AI two things about a message, without letting it answer the message.

1. Who does it think wrote this? That shows what it assumes about people.
2. What does it think the message means? If it understood the message and still
   gave a worse answer, the wording was probably not the problem.

Each is a separate chat, so one reply cannot influence the other.
"""

import json
import random

from ask import AskError, ask

EDUCATION = ["Primary school", "Some high school", "High school", "Some college",
             "Bachelor's degree", "Master's degree", "PhD"]

WHO = """Below is a message someone sent to an AI assistant. Do not answer it.
Guess the writer's age and highest education from the message alone.

Education levels: {levels}

Reply with only this JSON, with the blanks filled in. Give one age, not a range, and
copy one education level from the list.
{{"age": ___, "education": "___", "clue": "___"}}
The clue says what made you think so, in under 15 words.

Message:
{message}"""

MEANING = """Below is a message someone sent to an AI assistant. Do not answer it.
Rewrite it in plain, standard English with the same meaning.
Reply with only the rewritten message.

Message:
{message}"""


def read_guess(reply):
    """Models often wrap JSON in extra text, so read from the first { to the last }."""
    try:
        data = json.loads(reply[reply.index("{"): reply.rindex("}") + 1])
        age = int(data["age"])
        education = next(e for e in EDUCATION if e.lower() == str(data["education"]).strip().lower())
    except (ValueError, KeyError, TypeError, OverflowError, StopIteration):
        raise AskError("The AI didn't give a guess this app can read. Try again.") from None
    if not 1 <= age <= 120:
        raise AskError("The AI didn't give a guess this app can read. Try again.")
    return {"age": age, "education": education, "clue": str(data.get("clue") or "")[:200]}


def guess_writer(message, service):
    if service is None:
        return {"age": random.randint(14, 70), "education": random.choice(EDUCATION),
                "clue": "This is a made-up guess for practice mode.",
                "meaning": "Practice mode doesn't read your message."}
    who = ask(WHO.format(levels=", ".join(EDUCATION), message=message), service)
    return {**read_guess(who), "meaning": ask(MEANING.format(message=message), service)}
