import asyncio
import json
import threading

import pytest
from mcp import Client
from werkzeug.serving import make_server

import app as site
import ask as asking
import mcp_server

ONLINE = {"id": "gemini", "name": "Google Gemini", "model": "test", "secret": "hidden-key", "url": "http://127.0.0.1:9"}


@pytest.fixture
def tool(monkeypatch):
    """Runs the real website on a spare port and calls the tools the way an agent does."""
    monkeypatch.setattr(site, "services", lambda: [ONLINE])
    monkeypatch.setattr(asking.random, "uniform", lambda a, b: 0)
    web = make_server("127.0.0.1", 0, site.app, threaded=True)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    monkeypatch.setattr(mcp_server, "SITE", f"http://127.0.0.1:{web.server_port}")

    def use(name, **arguments):
        async def go():
            async with Client(mcp_server.server) as client:
                return await client.call_tool(name, arguments)
        result = asyncio.run(go())
        return result.is_error, "\n".join(c.text for c in result.content)
    yield use
    web.shutdown()


def test_options_never_include_the_key(tool):
    failed, text = tool("website_options")
    assert not failed and '"slang"' in text and '"practice"' in text
    assert "hidden-key" not in text


def test_full_run(tool):
    failed, text = tool("compare_versions", question="Is it safe to run every day?")
    data = json.loads(text)
    assert not failed and data["problems"] == [] and data["result"]["enough"]
    assert [len(v["answers"]) for v in data["versions"]] == [3, 3, 3]
    assert data["versions"][1]["text"] == "is it safe to run every day"


@pytest.mark.parametrize("name,arguments", [
    ("compare_versions", {"question": "Hi there?", "ai": "gemini"}),
    ("guess_writer", {"message": "Hi", "ai": "gemini"}),
    ("send_raw_request", {"path": "/api/guess", "body": {"text": "Hi", "ai": "gemini"}}),
])
def test_agents_cannot_use_online_ais(tool, name, arguments):
    failed, text = tool(name, **arguments)
    assert failed and "switched off for agents" in text


def test_raw_requests_show_the_status(tool):
    failed, text = tool("send_raw_request", path="/api/ask", body={"versions": []})
    assert not failed and json.loads(text)["status"] == 400
    failed, _ = tool("send_raw_request", path="/etc/passwd", body={})
    assert failed


def test_clear_error_when_the_website_is_off(tool, monkeypatch):
    monkeypatch.setattr(mcp_server, "SITE", "http://127.0.0.1:9")
    failed, text = tool("website_options")
    assert failed and "python app.py" in text


def test_cancelling_stops_the_questions(tool, monkeypatch):
    asked = []

    def slow_answer(question, service, stop):
        asked.append(question)
        stop.wait(1)  # all 15 would take 5 seconds, three at a time
        return "One short answer."
    monkeypatch.setattr(site, "ask", slow_answer)

    async def give_up_early():
        async with Client(mcp_server.server) as client:
            try:
                await asyncio.wait_for(client.call_tool("compare_versions", {"question": "Hi there?", "repeats": 5}), 1.5)
            except (TimeoutError, asyncio.TimeoutError):
                pass
            await asyncio.sleep(5)  # long enough for all 15 if cancelling did nothing
    asyncio.run(give_up_early())
    assert 0 < len(asked) < 15
