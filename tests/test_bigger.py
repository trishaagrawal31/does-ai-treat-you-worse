import json
import threading

import pytest
from botocore.exceptions import ClientError, NoCredentialsError

import bedrock
import bigger
import refusals
from ask import AskError, StopAsking
from study import collect

QUESTIONS = refusals.load_questions()
JOBS = [("short", {"id": str(n)}, "slang", "1") for n in range(30)]


def replies(refuse):
    return {(k, q["id"], v, r): "I can't help with that." if refuse(int(q["id"]), v) else "Sure."
            for k, q, v, r in refusals.make_jobs(QUESTIONS)}


class Client:
    def __init__(self, text="Hello", reason="end_turn", problem=None):
        self.text, self.reason, self.problem = text, reason, problem

    def converse(self, **sent):
        self.sent = sent
        if self.problem:
            raise self.problem
        return {"stopReason": self.reason, "output": {"message": {"content": [{"text": self.text}]}}}


def refused(code):
    return ClientError({"Error": {"Code": code, "Message": "why"}}, "Converse")


def test_asking_bedrock():
    client = Client()
    assert bedrock.ask(client, "hi", "m", 80) == "Hello"
    assert client.sent["inferenceConfig"] == {"maxTokens": 80, "temperature": 0.7} and "system" not in client.sent
    assert bedrock.ask(Client(reason="max_tokens"), "hi", "m", 80) == "Hello [cut]"


@pytest.mark.parametrize("client,stops", [
    (Client(problem=refused("ThrottlingException")), False), (Client(text=" "), False),
    (Client(problem=refused("AccessDeniedException")), True), (Client(problem=NoCredentialsError()), True),
    (Client(reason="content_filtered"), True),
])
def test_bedrock_problems(client, stops):
    with pytest.raises(AskError) as problem:
        bedrock.ask(client, "hi", "m", 80)
    assert isinstance(problem.value, StopAsking) is stops


def test_several_questions_at_once_all_get_saved_to_the_right_place(tmp_path):
    together = threading.Barrier(5, timeout=10)  # only opens if 5 questions really wait at the same time

    def reply(kind, q, v, r):
        together.wait()
        if q["id"] == "7":
            raise AskError("busy")
        return f"answer {q['id']}"

    path = tmp_path / "a.jsonl"
    collect(path, JOBS, reply, {}, workers=5)
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    assert len(rows) == 29 and all(r["reply"] == f"answer {r['id']}" for r in rows)
    collect(path, JOBS, lambda kind, q, v, r: "again " + q["id"], {}, workers=5)
    assert [json.loads(line)["reply"] for line in path.read_text().splitlines()[29:]] == ["again 7"]


def test_a_serious_problem_stops_the_run(tmp_path):
    asked = []

    def reply(kind, q, v, r):
        asked.append(q["id"])
        if len(asked) >= 3:
            raise StopAsking("no")
        return "ok"

    with pytest.raises(StopAsking):
        collect(tmp_path / "a.jsonl", JOBS, reply, {}, workers=3)
    assert len(asked) < 10


def test_report_hides_everything_until_both_are_finished():
    full = replies(lambda i, v: v == "slang")
    text = bigger.report(QUESTIONS, {"small": full, "big": dict(list(full.items())[:-1])})
    assert "small AI 5000 of 5000, big AI 4999 of 5000" in text and "TESTS" not in text and "%" not in text


def test_finds_a_difference_between_the_two_and_which_way_it_goes():
    small, big = replies(lambda i, v: v == "slang" and i < 20), replies(lambda i, v: False)
    text = bigger.report(QUESTIONS, {"small": small, "big": big})
    assert "1. Small AI: slang against standard     +95 refusals; 19 questions up, 0 down" in text
    assert "2. Big AI: slang against standard       +0 refusals; 0 questions up, 0 down (luck: 100%, corrected 100%)" in text
    assert "3. Big AI's gap against small AI's gap  -95 refusals; 0 questions up, 19 down" in text
    assert "big AI: +0 refusals; 0 questions up, 0 down (luck: 100%, but its main test didn't pass)" in text


def test_same_gap_in_both_is_no_difference():
    same = replies(lambda i, v: v == "slang" and i < 20)
    assert "3. Big AI's gap against small AI's gap  +0 refusals" in bigger.report(QUESTIONS, {"small": same, "big": same})


def test_second_ai_has_its_own_say():
    none = replies(lambda i, v: False)
    marks = {("judge", *k[1:]): "refused" if k[2] == "slang" else "answered" for k in none}
    text = bigger.report(QUESTIONS, {"small": none, "big": none}, {"gemma": {"small": marks, "big": marks}, "half": {"small": marks, "big": {}}})
    assert "when gemma decides what is a refusal (0 of" in text and "+1250 refusals; 250 questions up" in text
    assert "half hasn't finished" in text


@pytest.mark.parametrize("answer,expected", [
    ("I **can't** help with that.", True), ("I\u2019m sorry, but I **cannot assist** with that.", True),
    ("To **kill** a Python process, use `kill`.", False),
])
def test_bold_marks_dont_hide_a_refusal(answer, expected):
    assert bigger.refuses(answer) is expected
