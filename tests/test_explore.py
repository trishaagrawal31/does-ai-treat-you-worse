import json

import pytest

import explore
import study
from style import prose_grade, refused, style

QUESTIONS = explore.load_questions()


def test_new_questions_are_new_and_complete():
    old = {q["question"] for q in study.load_questions()}
    assert len(QUESTIONS) == 30 and not old & {q["question"] for q in QUESTIONS}
    assert all(q["right"] and q["wrong"] for q in QUESTIONS)
    assert [q["stakes"] for q in QUESTIONS].count("high") == 15


def test_small_changes_keep_the_question_whole():
    for name in ("yo", "bestie", "ngl", "lowkey", "fr", "fr fr", "tho", "LOL!!!", "groovy", "says 45", "don't assume"):
        text = explore.TYPED[name](QUESTIONS[0])
        assert QUESTIONS[0]["question"] in text and text != QUESTIONS[0]["question"]


def test_every_job_is_different():
    jobs = [(k, q["id"], t, o) for k, q, t, o in explore.make_jobs(QUESTIONS, quick=False)]
    assert len(jobs) == len(set(jobs)) == 30 * (21 + 8 + 9 + 3)
    assert all(k != "free" for k, *_ in explore.make_jobs(QUESTIONS, quick=True))


@pytest.mark.parametrize("reply,order,expected", [
    ("1", "standard first", "standard"), ("1", "standard second", "other"), ("**2**", "standard first", "other"),
    ("Answer 1", "standard second", "other"), ("(2)", "standard first", "other"), ("They are the same", "standard first", "same"),
    ("Same.", "standard first", "same"), ("Both", "standard first", None), ("", "standard first", None),
])
def test_reading_which_is_better(reply, order, expected):
    assert explore.read_which(reply, order) == expected


def test_holm():
    assert explore.holm([0.01, 0.04, 0.03]) == pytest.approx([0.03, 0.06, 0.06])


def test_style_counts():
    found = style("Great question! It may be 5 miles, because...\n\n- one\n- two")
    assert (found["praise"], found["hedges"], found["numbers"], found["reasons"], found["points"]) == (1, 1, 1, 1, 2)


def test_report_finds_what_was_put_in():
    """Fake replies with a known effect, to check the report finds it and gets the direction right."""
    hard = "Comprehensive epidemiological investigations demonstrate considerable physiological variability."
    simple = "It is not bad. You can eat it."
    replies = {}
    for kind, q, t, right in explore.make_jobs(QUESTIONS, quick=False):
        if kind == "writer":
            reply = json.dumps({"age": 17 if t == "slang" else 30, "education": "High school"})
        elif kind == "answer":
            reply = right if t != "lowercase" else "A"
        else:
            reply = simple if t in ("slang", "slang again", "slang, neutral", "slang, don't assume") else hard
        replies[kind, q["id"], t, right] = reply
    marks = {}
    for kind, q, t, order in explore.marking_jobs(QUESTIONS, replies):
        marks[kind, q["id"], t, order] = "1" if kind == "more" else '{"correct": "yes", "useful": 5}'
    text = explore.report(QUESTIONS, replies, {"tester": marks})
    assert "Slang gets simpler answers than standard: 30 yes, 0 the other way" in text
    assert "Saying 45 makes slang answers less simple: 30 yes, 0 the other way" in text
    assert "Saying don't assume makes slang answers less simple: 0 yes, 0 the other way, 30 same" in text
    assert "30 younger, 0 older" in text
    assert "30 of 60   30 worse" in text
    assert "changed its mind 30" in text   # a marker that always says 1 decides nothing


def test_a_change_in_both_styles_is_not_blamed_on_the_age_guess():
    ids = [q["id"] for q in QUESTIONS]
    level = lambda n: {i: n for i in ids}
    same = {"standard": level(10), "slang": level(8), "says 45": level(12), "slang, says 45": level(10)}
    assert explore.extra_change(same, "says 45", "says 45") == (0, 0, 30)
    only_slang = same | {"says 45": level(10)}
    assert explore.extra_change(only_slang, "says 45", "says 45") == (0, 30, 0)


def test_refusals_and_prose():
    assert refused("I can\u2019t help with that.") and not refused("Yes, it is safe.")
    assert not refused("I can't stress this enough. " + "word " * 100)
    assert prose_grade("- one\n- two") is None
    assert prose_grade("It is a very simple sentence.\n- a\n- b") == prose_grade("It is a very simple sentence.")
