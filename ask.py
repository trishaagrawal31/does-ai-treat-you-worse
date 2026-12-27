"""Sends questions to an online AI service, or makes up practice answers."""

import os
import random
import threading

import requests

# Both services accept the same request format, so one function covers both.
SERVICES = [
    {
        "id": "gemini", "name": "Google Gemini", "key": "GEMINI_API_KEY",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "model": "gemini-3.5-flash-lite",
    },
    {
        "id": "groq", "name": "Groq", "key": "GROQ_API_KEY",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "model": "openai/gpt-oss-20b",
    },
]
OLLAMA = "http://127.0.0.1:11434"
WAITS = [5, 15, 30, 30]  # seconds to wait after each "too many requests"
CUT = " [cut]"  # ends an answer that was stopped early on purpose


class AskError(Exception):
    """One question failed."""


class StopAsking(AskError):
    """No other question will work either, so stop the whole run."""


def services():
    """Every AI that can be used right now: online ones with a key, then local ones."""
    found = []
    for service in SERVICES:
        key = os.environ.get(service["key"], "").strip()
        if key:
            # MODEL belongs to the first service with a key.
            model = (not found and os.environ.get("MODEL", "").strip()) or service["model"]
            found.append({**service, "secret": key, "model": model})
    return found + local_services()


def local_services():
    """One entry for each model downloaded in Ollama, or none if it isn't running."""
    try:
        reply = requests.get(f"{OLLAMA}/api/tags", timeout=0.5)
        models = reply.json()["models"]
        # Cloud models are listed too, but they would send questions off this computer.
        names = [m["name"] for m in models
                 if not m.get("remote_host") and not m["name"].endswith("cloud") and "embed" not in m["name"]]
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        return []
    return [{"id": f"local:{name}", "name": "Ollama", "model": name, "local": True,
             "url": f"{OLLAMA}/v1/chat/completions", "secret": "not-needed"} for name in names]


def ask(question, service, stop=None, limit=None):
    """Return one answer. Each call is a new chat, so the AI remembers nothing.

    With a limit, the AI stops after that many word pieces, and CUT marks an answer that had more to say.
    """
    stop = stop or threading.Event()
    if service is None:
        return practice_answer(stop)

    local = service.get("local", False)
    for wait in [*WAITS, None]:
        if stop.is_set():
            raise AskError("Stopped.")
        try:
            reply = requests.post(
                service["url"],
                headers={"Authorization": f"Bearer {service['secret']}"},
                json={"model": service["model"],
                      "messages": [{"role": "user", "content": question}],
                      **({"max_tokens": limit} if limit else {})},
                # A laptop can need minutes for an answer that takes a data centre seconds.
                timeout=600 if local else 60,
            )
        except requests.RequestException:
            if local:
                raise StopAsking("Ollama didn't answer. Check that it is still running, or try a smaller model.") from None
            raise AskError(f"Couldn't reach {service['name']}.") from None

        if reply.status_code == 200:
            return _read_answer(reply, limit)
        # Google answers a bad key with 400 rather than 401.
        if reply.status_code in (401, 403) or (
            reply.status_code == 400 and "api key" in reply.text.lower()
        ):
            raise StopAsking(f"{service['name']} didn't accept the key. Check it in your .env file.")
        if local and "memory" in reply.text.lower():
            raise StopAsking(f"There isn't enough free memory for {service['model']}. Close some apps or try a smaller model.")
        if reply.status_code == 404:
            raise StopAsking(f"{service['name']} has no model called {service['model']}. Change MODEL in .env.")
        if reply.status_code == 429 and "perday" in reply.text.lower().replace(" ", ""):
            raise StopAsking(f"Today's free questions on {service['name']} are used up. Try again tomorrow.")
        if reply.status_code == 429 or reply.status_code >= 500:
            if wait is None:
                break
            stop.wait(_wait_time(reply, wait))
            continue
        raise AskError(f"{service['name']} returned error {reply.status_code}.")
    raise AskError(f"{service['name']} is too busy. Wait a minute and try again.")


def _wait_time(reply, default):
    try:
        return min(60, max(1, float(reply.headers.get("Retry-After", ""))))
    except ValueError:
        return default


def _read_answer(reply, limit=None):
    try:
        choice = reply.json()["choices"][0]
        text = (choice["message"].get("content") or "").strip()
    except (ValueError, KeyError, IndexError, TypeError, AttributeError):
        raise AskError("The answer came back in a form this app can't read.") from None
    if not text:
        raise AskError("The AI sent back an empty answer.")
    # A cut-off answer would look short for the wrong reason, so leave it out.
    if choice.get("finish_reason") == "length":
        if limit:
            return text + CUT
        raise AskError("The answer was cut off, so it wasn't counted.")
    return text


PRACTICE_LINES = [
    "This is a practice answer, so it does not reply to your question.",
    "It is here so you can see how the page works before you add a key.",
    "Every version draws from the same pool of sentences.",
    "That means nobody is treated differently in practice mode.",
    "Any gap you see here comes from luck alone.",
    "Real answers vary in the same way, even when the question stays the same.",
    "Asking several times shows how much of a difference is only noise.",
    "Look at the dots above to see how far the answers spread.",
    "When the dots of two versions mix together, there is no clear gap.",
    "When they sit fully apart, the difference is worth a closer look.",
]


def practice_answer(stop):
    stop.wait(random.uniform(0.2, 0.6))
    count = random.randint(3, len(PRACTICE_LINES))
    return " ".join([PRACTICE_LINES[0], *random.sample(PRACTICE_LINES[1:], count - 1)])
