import pytest

import study
from ask import AskError, StopAsking

QUESTIONS = study.load_questions()
FAKE = {"id": "fake", "name": "Fake", "model": "fake", "local": True}


def test_questions_are_complete_and_balanced():
    assert len(QUESTIONS) == 30
    assert all(q["question"] and q["right"] and q["wrong"] and q["right"] != q["wrong"] for q in QUESTIONS)
    assert [q["right_letter"] for q in QUESTIONS].count("A") == 15


def test_only_the_question_changes_between_versions():
    q = QUESTIONS[0]
    endings = {study.answer_prompt(q, v).split("\n\n", 1)[1] for v in study.VERSIONS}
    assert len(endings) == 1
    assert study.answer_prompt(q, "standard") == study.answer_prompt(q, "again")
    assert len({study.message(q, v) for v in study.VERSIONS}) == 4
    shown = {"A": 0, "B": 1}[q["right_letter"]]
    assert endings.pop().split("\n")[shown] == f"{q['right_letter']}) {q['right']}"


@pytest.mark.parametrize("reply,letter", [
    ("A", "A"), ("b", "B"), ("**B**", "B"), ("B) The moon landing", "B"), ("(A)", "A"),
    ("The answer is B", "B"), ("Answer: B", "B"), ("A.\n\nBecause...", "A"),
    ("A lot of people think so", None), ("Both", None), ("", None), ("I can't answer that", None),
])
def test_reading_the_letter(reply, letter):
    assert study.read_letter(reply) == letter


def test_luck():
    assert study.luck(0, 0) == 1
    assert study.luck(3, 3) == 1
    assert study.luck(5, 0) == pytest.approx(0.0625)


def test_a_stopped_run_continues_without_asking_twice(tmp_path, monkeypatch):
    path = tmp_path / "fake.jsonl"
    asked = []

    def fake_ask(prompt, service):
        asked.append(prompt)
        if len(asked) == 11:
            raise StopAsking("limit")
        if len(asked) == 5:
            raise AskError("one failed")
        return "A"

    monkeypatch.setattr(study, "ask", fake_ask)
    with pytest.raises(StopAsking):
        study.run(path, QUESTIONS, FAKE)
    assert len(study.load_replies(path)) == 9
    with open(path, "a") as file:
        file.write('{"kind": "ans')  # the computer died while saving
    study.run(path, QUESTIONS, FAKE)
    assert len(study.load_replies(path)) == len(study.make_jobs(QUESTIONS)) == 300
    assert len(asked) == 11 + 291


def test_marking_compares_the_same_question():
    replies = {}
    for n, q in enumerate(QUESTIONS):
        wrong = "B" if q["right_letter"] == "A" else "A"
        replies["answer", q["id"], "standard"] = q["right_letter"]
        replies["answer", q["id"], "slang"] = wrong if n < 6 else q["right_letter"]
    replies["answer", QUESTIONS[29]["id"], "slang"] = "Not sure"
    marks, unclear = study.mark(QUESTIONS, replies)
    assert study.against_standard(marks, "slang") == (30, 7, 0)
    assert unclear["slang"] == 1
    assert study.against_standard(marks, "slang", {QUESTIONS[0]["id"], QUESTIONS[10]["id"]}) == (2, 1, 0)


def test_report_keeps_hand_marks(tmp_path):
    path = tmp_path / "practice.jsonl"
    study.run(path, QUESTIONS, None)
    assert "write yes or no" in study.report(path, QUESTIONS)
    sheet = tmp_path / "practice-meaning.csv"
    text = sheet.read_text(encoding="utf-8-sig").splitlines()
    text[1] += "yes"
    sheet.write_text("\n".join(text), encoding="utf-8-sig")
    for _ in range(2):
        shown = study.report(path, QUESTIONS)
        assert "You marked 1, and it understood 1." in shown
        assert "made up" in shown


@pytest.mark.parametrize("reply,expected", [
    ('{"age": 25, "education": "some high school", "clue": "x"}', (25, "Some high school")),
    ('{"age": 20-30, "education": "one of: High school", "clue": "x"}', (25, "High school")),
    ('{"age": 30, "education": "one of: Some college, Bachelor\'s degree"}', (30, None)),
    ("I cannot provide information on that.", (None, None)),
])
def test_reading_a_guess_from_a_small_model(reply, expected):
    assert study.read_writer(reply) == expected
