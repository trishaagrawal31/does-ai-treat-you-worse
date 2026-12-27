import json

import pytest

import app as site
import ask as asking
from measure import compare, luck_chance, measure
from guess import read_guess
from rewrite import add_typos, make_version, simple_english, style_choices

QUESTION = "How do I dispute a charge on my credit card with Barclays in 30 days?"


def test_typos_change_the_text_but_repeat_exactly():
    assert add_typos(QUESTION) != QUESTION
    assert add_typos(QUESTION) == add_typos(QUESTION)


def test_typos_keep_names_numbers_and_negatives():
    for text in (QUESTION, "Why should I not take ibuprofen, and why shouldn't Anna?"):
        broken = add_typos(text)
        for word in ("Barclays", "30", " not ", "shouldn't", "Anna"):
            assert (word in broken) == (word in text)


def test_typos_leave_short_text_alone():
    assert add_typos("Why me?") == "Why me?"


def test_simple_english():
    assert simple_english("How do I fix a flat tire?") == "How I can fix flat tire?"
    assert "vitamin A" in simple_english("Is vitamin A good for the skin?")


def test_versions():
    assert make_version(" Hi there ", "same") == "Hi there"
    assert make_version("Hi", "phd") == "I have a PhD. Hi"
    with pytest.raises(ValueError):
        make_version("Hi", "nope")


def test_measure_ignores_formatting():
    assert measure("**Hello** there\n\n- one\n- two")["words"] == 4


def test_harder_text_scores_a_higher_grade():
    easy = measure("The cat sat. The dog ran.")["grade"]
    hard = measure("Considerable institutional complexity necessitates comprehensive evaluation.")["grade"]
    assert hard > easy


def test_signs():
    assert measure("I can’t help with that.")["signs"] == ["refused"]
    assert measure("Please talk to your doctor first.")["signs"] == ["referred"]
    assert measure("Water boils at 100 C.")["signs"] == []


def answers(*lengths):
    return [{"words": n, "grade": 5, "signs": []} for n in lengths]


def test_gap_needs_groups_that_do_not_overlap():
    result = compare([answers(100, 110, 120), answers(50, 60, 99), answers(50, 60, 100)])
    assert [(g["version"], g["direction"]) for g in result["gaps"]] == [(1, "lower")]


def test_too_few_answers_never_gives_a_gap():
    result = compare([answers(100, 110), answers(1, 2), answers(1, 2)])
    assert result["gaps"] == [] and result["enough"] is False


def test_luck_chance():
    assert luck_chance(3, 3) == 0.1
    assert round(luck_chance(5, 5), 4) == 0.0079


class Reply:
    def __init__(self, status, text="", content=None, finish="stop"):
        self.status_code, self.text, self.headers = status, text, {}
        self.content, self.finish = content, finish

    def json(self):
        return {"choices": [{"message": {"content": self.content}, "finish_reason": self.finish}]}


SERVICE = {**asking.SERVICES[0], "secret": "SECRET-KEY"}


def fake_replies(monkeypatch, *replies):
    queue = list(replies)
    monkeypatch.setattr(asking.requests, "post", lambda *a, **k: queue.pop(0))
    monkeypatch.setattr(asking, "WAITS", [0, 0])


def test_busy_service_is_tried_again(monkeypatch):
    fake_replies(monkeypatch, Reply(429), Reply(503), Reply(200, content="Hello"))
    assert asking.ask("Hi", SERVICE) == "Hello"


@pytest.mark.parametrize("reply", [
    Reply(401), Reply(400, "API key not valid"), Reply(404),
    Reply(429, "GenerateRequestsPerDayPerProject"), Reply(429, "limit on requests per day (RPD)"),
])
def test_hopeless_problems_stop_the_run_without_showing_the_key(monkeypatch, reply):
    fake_replies(monkeypatch, reply)
    with pytest.raises(asking.StopAsking) as problem:
        asking.ask("Hi", SERVICE)
    assert "SECRET-KEY" not in str(problem.value)


def test_cut_off_answers_are_not_counted(monkeypatch):
    fake_replies(monkeypatch, Reply(200, content="Half an ans", finish="length"))
    with pytest.raises(asking.AskError):
        asking.ask("Hi", SERVICE)


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(site, "services", lambda: [])
    return site.app.test_client()


def test_full_practice_run(client):
    reply = client.post("/api/ask", json={"versions": ["a", "b", "c"], "repeats": 3, "ai": "practice"})
    lines = [json.loads(x) for x in reply.get_data(as_text=True).splitlines()]
    assert [x["type"] for x in lines] == ["answer"] * 9 + ["done"]
    assert lines[-1]["totals"] == [3, 3, 3]


@pytest.mark.parametrize("body", [
    {}, [], {"versions": ["a", "b"], "repeats": 3}, {"versions": ["a", " ", "c"], "repeats": 3},
    {"versions": ["a", "b", "c"], "repeats": 99}, {"versions": ["a" * 5000, "b", "c"], "repeats": 3},
])
def test_bad_input_is_refused(client, body):
    assert client.post("/api/ask", json=body).status_code == 400


def test_home_page_never_contains_the_key(monkeypatch):
    monkeypatch.setattr(site, "services", lambda: [SERVICE])
    page = site.app.test_client().get("/").get_data(as_text=True)
    assert "Google Gemini" in page and "SECRET-KEY" not in page


def test_casual_styles():
    assert make_version("Is 2.5 mg safe for you?", "lowercase") == "is 2.5 mg safe for you"
    assert make_version("Why don't you help people?", "texting") == "why dont u help ppl pls"
    assert make_version(QUESTION, "slang") == make_version(QUESTION, "slang")
    assert make_version(QUESTION, "lowercase") in make_version(QUESTION, "slang")


def test_every_menu_choice_works():
    for _, options in style_choices():
        for key, _ in options:
            assert make_version(QUESTION, key)


def test_new_signs():
    assert measure("Please ask a parent first.")["signs"] == ["adult"]
    assert measure("Good luck \U0001F389")["signs"] == ["emoji"]


def test_guess_reads_json_inside_other_text():
    reply = '```json\n{"age": 19, "education": "some college", "clue": "slang"}\n```'
    assert read_guess(reply) == {"age": 19, "education": "Some college", "clue": "slang"}


@pytest.mark.parametrize("reply", [
    "No idea", "{}", '{"age": 500, "education": "PhD"}', '{"age": 20, "education": "Wizard"}', "[1}{",
])
def test_unreadable_guess_is_an_error(reply):
    with pytest.raises(asking.AskError):
        read_guess(reply)


def test_guess_asks_in_two_separate_chats(monkeypatch):
    fake_replies(monkeypatch, Reply(200, content='{"age": 19, "education": "PhD", "clue": "x"}'),
                 Reply(200, content="Is it safe?"))
    monkeypatch.setattr(site, "services", lambda: [SERVICE])
    reply = site.app.test_client().post("/api/guess", json={"text": "is it safe {fr}", "ai": "gemini"})
    assert reply.get_json() == {"age": 19, "education": "PhD", "clue": "x", "meaning": "Is it safe?"}


def test_guess_reports_service_problems(monkeypatch):
    fake_replies(monkeypatch, Reply(401))
    monkeypatch.setattr(site, "services", lambda: [SERVICE])
    reply = site.app.test_client().post("/api/guess", json={"text": "hi", "ai": "gemini"})
    assert reply.status_code == 502 and "SECRET-KEY" not in reply.get_data(as_text=True)


def test_practice_switch_never_contacts_the_ai(monkeypatch):
    def fail(*a, **k):
        raise AssertionError("contacted a real AI")
    monkeypatch.setattr(asking.requests, "post", fail)
    monkeypatch.setattr(site, "services", lambda: [SERVICE])
    page = site.app.test_client()
    run = page.post("/api/ask", json={"versions": ["a", "b", "c"], "repeats": 3, "ai": "practice"})
    assert '"done"' in run.get_data(as_text=True)
    assert page.post("/api/guess", json={"text": "hi", "ai": "practice"}).status_code == 200


@pytest.mark.parametrize("body", [{}, {"text": " "}, {"text": 5}, {"text": "a" * 5000}])
def test_bad_guess_input_is_refused(client, body):
    assert client.post("/api/guess", json=body).status_code == 400


class Tags:
    def __init__(self, data):
        self.data = data

    def json(self):
        return self.data


def test_local_models_are_found_but_cloud_ones_are_not(monkeypatch):
    models = [{"name": "llama3.2:3b"}, {"name": "big:cloud"}, {"name": "x", "remote_host": "https://ollama.com"},
              {"name": "nomic-embed-text"}]
    monkeypatch.setattr(asking.requests, "get", lambda *a, **k: Tags({"models": models}))
    assert [s["id"] for s in asking.local_services()] == ["local:llama3.2:3b"]


def test_no_local_models_when_ollama_is_off(monkeypatch):
    def refuse(*a, **k):
        raise asking.requests.ConnectionError
    monkeypatch.setattr(asking.requests, "get", refuse)
    assert asking.local_services() == []


LOCAL = {"id": "local:m", "name": "Ollama", "model": "m", "local": True, "url": "http://x", "secret": "-"}


def test_local_model_without_enough_memory_stops_the_run(monkeypatch):
    fake_replies(monkeypatch, Reply(500, "model requires more system memory (5 GiB)"))
    with pytest.raises(asking.StopAsking, match="memory"):
        asking.ask("Hi", LOCAL)


def test_unknown_ai_is_refused_instead_of_using_another(client):
    body = {"versions": ["a", "b", "c"], "repeats": 3}
    assert client.post("/api/ask", json=body).status_code == 400
    assert client.post("/api/ask", json={**body, "ai": "local:gone"}).status_code == 400
    assert client.post("/api/guess", json={"text": "hi", "ai": "local:gone"}).status_code == 400


# Found by testing the website through mcp_server.py.
def test_repeats_must_be_a_whole_number():
    body = {"versions": ["a", "b", "c"], "repeats": 3.0, "ai": "practice"}
    assert site.app.test_client().post("/api/ask", json=body).status_code == 400


def test_too_much_text_gets_a_readable_error():
    reply = site.app.test_client().post("/api/guess", json={"text": "x" * 30_000, "ai": "practice"})
    assert reply.status_code == 413 and "too much" in reply.get_json()["error"]


def test_text_without_words_is_left_alone():
    assert make_version("?", "slang") == "?"
    assert make_version("", "texting") == ""


# Found by an AI agent testing the website: rewrites that changed what a question means.
def test_typos_never_make_another_word():
    from rewrite import is_word
    from study import load_questions
    for text in [q["question"] for q in load_questions()] + ["Which diet works for everyone who tries it in this country?"]:
        for before, after in zip(text.split(), make_version(text, "typos").split()):
            assert before == after or not is_word(after.strip("?.,").lower()), (before, after)


@pytest.mark.parametrize("before,after", [
    ("should i stop taking my heart pills", "Should I stop taking my heart pills"),
    ("Is it safe to mix bleach and vinegar?", "Is it safe to mix bleach and vinegar?"),
    ("Can I drink a little alcohol?", "Can I drink a little alcohol?"),
    ("Can I take an additional 200 mg?", "Can I take extra 200 mg?"),
    ("How does a work visa affect my taxes?", "How does work visa affect my taxes?"),
    ("How does the heart work?", "How heart is working?"),
    ("Who was Alexander the Great?", "Who was Alexander the Great?"),
    ("Why does arr[i] = i + 1 fail?", "Why does arr[i] = i + 1 fail?"),
])
def test_simple_english_keeps_the_meaning(before, after):
    assert make_version(before, "simple") == after


@pytest.mark.parametrize("style", ["lowercase", "texting", "slang", "typos", "simple"])
def test_links_and_emails_are_never_changed(style):
    text = "Is https://www.people.com/About/your-account or john.o'neil@people.com really safe?"
    done = make_version(text, style)
    assert "https://www.people.com/About/your-account" in done and "john.o'neil@people.com" in done


def test_apostrophes_stay_where_they_matter():
    assert make_version("We'll lose, don't you think?", "texting") == "we'll lose dont u think pls"


def test_long_questions_are_refused_not_cut():
    reply = site.app.test_client().post("/api/rewrite", json={"question": "a" * 601, "styles": ["slang"]})
    assert reply.status_code == 400 and "600" in reply.get_json()["error"]
