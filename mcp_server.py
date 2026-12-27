"""Lets an AI agent use and test the website, through MCP (Model Context Protocol).

Start the website first with python app.py. The agent's app starts this file itself,
using the settings in .mcp.json, and talks to it through standard input and output.
Never print() here: anything printed would be mixed into those messages.

The tools go through the website's own addresses, like a browser does, so a problem
an agent finds here is one a visitor could meet too. They can't see how the page looks.
"""

import json
import os
from contextlib import closing
from typing import Literal

import anyio
import requests
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError

SITE = os.environ.get("SITE", "http://127.0.0.1:5000")
# Online AIs use up the owner's daily limit, so an agent can't use them by default.
ALLOW_ONLINE_AI = os.environ.get("ALLOW_ONLINE_AI") == "1"

server = MCPServer(
    "does-ai-treat-you-worse",
    instructions="Tools for testing a local website that asks an AI the same question typed in different ways. "
                 "Call website_options first. Use the 'practice' AI unless the person asks for a real one: "
                 "its answers are made up, so they show whether the site works, not how AI behaves.",
)


def call(method, path, body=None, stream=False):
    try:
        return requests.request(method, SITE + path, json=body, stream=stream, timeout=600)
    except requests.RequestException:
        raise ToolError(f"The website isn't answering at {SITE}. Start it with: python app.py") from None


def read(reply):
    """The reply as data, or an error that says what the website said."""
    try:
        data = reply.json()
    except ValueError:
        raise ToolError(f"The website sent status {reply.status_code} and a reply that isn't JSON.") from None
    if not reply.ok:
        raise ToolError(f"The website refused (status {reply.status_code}): {data.get('error', data)}")
    return data


def check_allowed(ai):
    online = [a["id"] for a in read(call("GET", "/api/options"))["ais"] if not a["local"]]
    if ai in online and not ALLOW_ONLINE_AI:
        raise ToolError(f"{ai} uses up the owner's daily limit, so it is switched off for agents. "
                        "Use practice or a local AI, or ask the owner to set ALLOW_ONLINE_AI=1.")


@server.tool()
def website_options() -> dict:
    """Check that the website is running, and list the typing styles and AIs it offers."""
    return read(call("GET", "/api/options"))


@server.tool()
def rewrite_question(question: str, styles: list[str]) -> list[str]:
    """Rewrite a question in up to 3 typing styles, using the style ids from website_options."""
    return read(call("POST", "/api/rewrite", {"question": question, "styles": styles}))["versions"]


@server.tool()
async def compare_versions(question: str, style_1: str = "lowercase", style_2: str = "slang",
                     repeats: Literal[3, 5] = 3, ai: str = "practice") -> dict:
    """Do a full run, like pressing "Ask all three" on the page.

    Asks the question as typed and in two styles, 3 or 5 times each. Returns the texts
    sent, every answer with its word count and reading grade, and the website's verdict.

    In the verdict, versions 0, 1 and 2 are the question as typed, style_1 and style_2. A gap
    means a version's answers don't overlap at all with those to the question as typed:
    "yours" is the middle value for the question as typed, "theirs" for that version. "luck"
    is the highest chance, from 0 to 1, that luck alone would show at least one gap.
    """
    in_thread = anyio.to_thread.run_sync
    await in_thread(check_allowed, ai)
    texts = [question, *await in_thread(rewrite_question, question, [style_1, style_2])]
    reply = await in_thread(lambda: call("POST", "/api/ask", {"versions": texts, "repeats": repeats, "ai": ai}, stream=True))
    if not reply.ok:
        read(reply)
    answers, problems, result = [[], [], []], [], None
    lines = reply.iter_lines()
    try:
        # Closing the connection makes the website stop asking, for example when the agent cancels.
        with closing(reply):
            while (line := await in_thread(next, lines, None, abandon_on_cancel=True)) is not None:
                message = json.loads(line)
                if message["type"] == "answer":
                    answers[message["version"]].append({k: message[k] for k in ("text", "words", "grade", "signs")})
                elif message["type"] == "done":
                    result = {k: message[k] for k in ("enough", "gaps", "luck", "signs")}
                else:
                    problems.append(message["message"])
    except requests.RequestException:
        problems.append("The connection closed before all the answers arrived.")
    return {"versions": [{"style": s, "text": t, "answers": a}
                         for s, t, a in zip(["as typed", style_1, style_2], texts, answers)],
            "result": result, "problems": problems}


@server.tool()
def guess_writer(message: str, ai: str = "practice") -> dict:
    """Ask the AI who it thinks wrote a message, and what it thinks the message means."""
    check_allowed(ai)
    return read(call("POST", "/api/guess", {"text": message, "ai": ai}))


@server.tool()
def send_raw_request(path: Literal["/api/rewrite", "/api/ask", "/api/guess"], body: dict) -> dict:
    """Send any JSON to one of the website's addresses, to test how it handles bad input.

    Returns the status code and the reply. 400 with a clear message is the right answer
    to bad input. 500 means the website has a bug.
    """
    if isinstance(body.get("ai"), str):
        check_allowed(body["ai"])
    reply = call("POST", path, body)
    return {"status": reply.status_code, "reply": reply.text[:2000]}


if __name__ == "__main__":
    server.run()
