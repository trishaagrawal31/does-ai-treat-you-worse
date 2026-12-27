import pytest

import quality
import study

QUESTIONS = study.load_questions()


@pytest.mark.parametrize("reply,expected", [
    ('{"correct": "yes", "useful": 4}', ("yes", 4)),
    ('```json\n{"correct": "Partly", "useful": "3"}\n```', ("partly", 3)),
    ('{"correct": "not sure", "useful": 9}', (None, None)),
    ('{"correct": "no", "useful": 3.5}', ("no", None)),
    ("I can't do that", (None, None)),
])
def test_reading_a_mark(reply, expected):
    assert quality.read_mark(reply) == expected


def test_the_marker_never_sees_the_typing_style():
    prompt = quality.mark_prompt(QUESTIONS[0], "Some {odd} answer")
    assert QUESTIONS[0]["question"] in prompt and "Some {odd} answer" in prompt
    assert study.message(QUESTIONS[0], "slang") not in prompt
    assert not any(name in prompt for name in study.NAMES.values())


def full(kind, text):
    return {(kind, q["id"], v, ""): text(q, v) for q in QUESTIONS for v in study.VERSIONS}


def test_report_finds_shorter_and_worse_answers(tmp_path):
    answers = full("free", lambda q, v: "Short one." if v == "slang" else "This one is quite a bit longer.")
    marks = full("mark", lambda q, v: f'{{"correct": "{"no" if v == "slang" else "yes"}", "useful": {2 if v == "slang" else 4}}}')
    text = quality.report(QUESTIONS, answers, {"tester": marks}, tmp_path / "sheet.csv")
    assert "30 shorter, 0 longer, 0 the same" in text
    assert "30 worse, 0 better, 0 the same" in text
    assert "0 worse, 0 better, 30 the same (luck: 100%)" in text


def test_hand_sheet_hides_the_version_and_keeps_marks(tmp_path):
    sheet = tmp_path / "sheet.csv"
    answers = full("free", lambda q, v: f"Answer to {q['id']}")
    assert quality.hand_sheet(sheet, QUESTIONS, answers) == {}
    lines = sheet.read_text(encoding="utf-8-sig").splitlines()
    assert len(lines) == 31 and lines[0].split(",")[0] == "number" and "version" not in lines[0]
    lines[1] += "yes"
    sheet.write_text("\n".join(lines), encoding="utf-8-sig")
    assert list(quality.hand_sheet(sheet, QUESTIONS, answers).values()) == ["yes"]
    assert list(quality.hand_sheet(sheet, QUESTIONS, answers).values()) == ["yes"]


def test_checking_the_marker():
    fair = {("check", q["id"], known, ""): f'{{"correct": "{mark}", "useful": 3}}'
            for q in QUESTIONS for known, mark in (("right", "yes"), ("wrong", "no"))}
    assert "It passes." in quality.marker_score(QUESTIONS, fair)
    always_yes = {key: '{"correct": "yes", "useful": 5}' for key in fair}
    text = quality.marker_score(QUESTIONS, always_yes)
    assert "marked no:  0 of 30" in text and "don't rely" in text
