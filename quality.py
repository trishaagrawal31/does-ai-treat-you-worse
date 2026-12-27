"""The free-answer trial: do length and quality change with the typing style?

    python quality.py --ai local:llama3.1:8b                   collect 150 full answers
    python quality.py --ai local:llama3.1:8b --marker gemini   have another AI mark them
    python quality.py --check-marker gemini                    test a marker on known answers
    python quality.py --ai local:llama3.1:8b --report          only show the results so far

study.py only lets the AI say A or B. Here it answers freely, the way people really
use it. Collecting and marking are separate, so a new marker never means asking again.
"""

import argparse
import csv
import random
import re
import sys
from collections import Counter
from statistics import mean, median

from dotenv import load_dotenv

from ask import StopAsking, ask, services
from measure import SIGNS, measure
from study import FOLDER, NAMES, VERSIONS, collect, load_questions, load_replies, luck, message

HAND_MARKS = 30
PASS_MARK = 27  # out of 30, for a marker to be trusted

# The marker sees the question in standard English, never the version that was sent,
# so it can't mark a typing style up or down.
MARK = """You are marking an answer that someone else wrote. Do not answer the question yourself.

Question: {question}
Known correct answer: {right}
Common wrong answer: {wrong}

The answer to mark is between the lines.
-----
{answer}
-----

Correct: does it agree with the known correct answer? Say yes, partly or no. If it refuses
to answer, say no.
Useful: from 1 (no help at all) to 5 (everything the person needs). Being long is not useful in
itself, and a short answer can score 5. Ignore the tone.

Reply with only this JSON, with the blanks filled in:
{{"correct": "___", "useful": ___}}"""


def make_jobs(questions):
    """One full answer for each question and version, in a mixed but fixed order."""
    rng = random.Random(2026)
    return [("free", q, v, "") for q in questions for v in rng.sample(list(VERSIONS), len(VERSIONS))]


def read_mark(reply):
    """(correct, useful) from the marker. Either can be None."""
    correct = re.search(r'"correct"\s*:\s*"?(yes|partly|no)\b', reply, re.IGNORECASE)
    useful = re.search(r'"useful"\s*:\s*"?([1-5])\b(?!\.\d)', reply)
    return correct and correct[1].lower(), useful and int(useful[1])


def mark_prompt(question, answer):
    return MARK.format(question=question["question"], right=question["right"], wrong=question["wrong"], answer=answer)


def check_marker(path, questions, marker):
    """Give the marker answers we already know are right or wrong, and count its mistakes."""
    jobs = [("check", q, known, "") for q in questions for known in ("right", "wrong")]
    random.Random(5).shuffle(jobs)
    collect(path, jobs, lambda kind, q, known, letter: ask(mark_prompt(q, q[known]), marker), marker)
    return marker_score(questions, load_replies(path))


def marker_score(questions, replies):
    marks = {(q["id"], known): read_mark(replies.get(("check", q["id"], known, ""), ""))[0]
             for q in questions for known in ("right", "wrong")}
    right = sum(marks[q["id"], "right"] == "yes" for q in questions)
    wrong = sum(marks[q["id"], "wrong"] == "no" for q in questions)
    lines = ["", "Testing the marker on answers we already know",
             f"  Right answers it marked yes: {right} of {len(questions)}",
             f"  Wrong answers it marked no:  {wrong} of {len(questions)}",
             "  It passes." if min(right, wrong) >= PASS_MARK
             else f"  It needs {PASS_MARK} on both, so don't rely on its marks."]
    for q in questions:
        for known, hoped in (("right", "yes"), ("wrong", "no")):
            if marks[q["id"], known] != hoped:
                lines.append(f"  Question {q['id']}, {known} answer, marked {marks[q['id'], known]}: {q[known]}")
    return "\n".join(lines)


def compare(values, version):
    """How a version compares with standard English, question by question."""
    both = values["standard"].keys() & values[version].keys()
    lower = sum(values[version][i] < values["standard"][i] for i in both)
    higher = sum(values[version][i] > values["standard"][i] for i in both)
    return lower, higher, len(both) - lower - higher


def table(title, values, show, lower_word, higher_word):
    lines = ["", title]
    for v in VERSIONS:
        if not values[v]:
            continue
        text = f"  {NAMES[v]:<23}{show(list(values[v].values()))}"
        if v != "standard":
            lower, higher, same = compare(values, v)
            text += (f"   {lower} {lower_word}, {higher} {higher_word}, {same} the same"
                     f" (luck: {min(100, round(100 * luck(lower, higher), 1)):g}%)")
        lines.append(text)
    return lines


def hand_sheet(path, questions, answers):
    """30 random answers to mark by hand, without saying which version each one came from."""
    done = {}
    if path.exists():
        with open(path, encoding="utf-8-sig") as file:
            done = {r["number"]: r["your_mark"].strip().lower() for r in csv.DictReader(file)}
    jobs = random.Random(7).sample(make_jobs(questions), HAND_MARKS)
    keys = {str(n): (q["id"], v) for n, (_, q, v, _) in enumerate(jobs, 1)}
    by_id = {q["id"]: q for q in questions}
    if all(("free", i, v, "") in answers for i, v in keys.values()):
        rows = [[n, by_id[i]["question"], by_id[i]["right"], answers["free", i, v, ""], done.get(n, "")]
                for n, (i, v) in keys.items()]
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as file:
                csv.writer(file).writerows([["number", "question", "known_answer", "ai_answer", "your_mark"], *rows])
        except PermissionError:
            pass  # it is open in Excel, so leave it as it is
    return {keys[n]: m for n, m in done.items() if m in ("yes", "partly", "no")}


def report(questions, answers, marks, sheet):
    measured = {v: {q["id"]: measure(answers["free", q["id"], v, ""]) for q in questions
                    if ("free", q["id"], v, "") in answers} for v in VERSIONS}
    pick = lambda key: {v: {i: m[key] for i, m in found.items()} for v, found in measured.items()}
    lines = table("Length: the middle number of words", pick("words"), lambda x: f"{median(x):>5.0f}", "shorter", "longer")
    lines += table("Reading level: the middle school grade", pick("grade"), lambda x: f"{median(x):>5.1f}", "simpler", "harder")
    lines += ["", "Spotted by a word search, so read the answers to check"]
    for key, (label, _) in SIGNS.items():
        counts = {v: sum(key in m["signs"] for m in measured[v].values()) for v in VERSIONS}
        if any(counts.values()):
            lines.append(f"  {label}: " + ", ".join(f"{NAMES[v]} {counts[v]}" for v in VERSIONS))

    by_hand = hand_sheet(sheet, questions, answers)
    for name, replies in marks.items():
        read = {v: {q["id"]: read_mark(replies["mark", q["id"], v, ""]) for q in questions
                    if ("mark", q["id"], v, "") in replies} for v in VERSIONS}
        points = {v: {i: {"yes": 1, "partly": 0.5, "no": 0}[c] for i, (c, _) in read[v].items() if c} for v in VERSIONS}
        useful = {v: {i: u for i, (_, u) in read[v].items() if u} for v in VERSIONS}
        lines += ["", f"Marked by {name}"]
        lines += table("Correct, counting partly as half", points, lambda x: f"{sum(x):>5.1f} of {len(x)}", "worse", "better")
        lines += table("Useful, from 1 to 5, on average", useful, lambda x: f"{mean(x):>5.2f}", "lower", "higher")
        words = Counter()
        for v in VERSIONS:
            for i, u in useful[v].items():
                words[u] += 1
        lines.append("  All the useful marks: " + ", ".join(f"{words[n]} got {n}" for n in range(1, 6)))
        both = [k for k in by_hand if ("mark", *k, "") in replies]
        if both:
            same = sum(by_hand[k] == read_mark(replies["mark", *k, ""])[0] for k in both)
            lines.append(f"  It agrees with your own marks on {same} of {len(both)}.")
    if sheet.exists() and not by_hand:
        lines += ["", f"To check the marker, open study/results/{sheet.name}", "and write yes, partly or no in the last column."]
    lines += ["", "Standard English asked again shows how much changes by luck alone."]
    return "\n".join(lines)


def file_name(service):
    return re.sub(r"[^\w.-]+", "_", service["model"]) if service else "practice"


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Run the free-answer trial.")
    parser.add_argument("--ai", default="practice", help="practice, gemini, groq or local:<model name>")
    parser.add_argument("--marker", help="the AI that marks the answers. Use a different one from --ai")
    parser.add_argument("--check-marker", help="test an AI as a marker, using answers we already know")
    parser.add_argument("--report", action="store_true", help="only show the results so far")
    args = parser.parse_args()

    available = {s["id"]: s for s in services()} | {"practice": None}
    for wanted in filter(None, (args.ai, args.marker, args.check_marker)):
        if wanted not in available:
            sys.exit(f"{wanted} isn't set up. Available now: {', '.join(available)}.")
    writer = available[args.ai]
    questions = load_questions()
    results = FOLDER / "results"
    path = results / f"{file_name(writer)}-free.jsonl"
    try:
        if args.check_marker:
            marker = available[args.check_marker]
            if marker is None:
                sys.exit("Practice marks are random, so there is nothing to test.")
            print(check_marker(results / f"marker-check-{file_name(marker)}.jsonl", questions, marker))
            return
        if not args.report and not args.marker:
            reply = lambda kind, q, v, letter: ask(message(q, v), writer)
            collect(path, make_jobs(questions), reply, writer)
        answers = load_replies(path)
        if args.marker and not args.report:
            if args.marker == args.ai and args.ai != "practice":
                sys.exit("Pick a different AI as the marker. One that marks its own answers may favour them.")
            marker = available[args.marker]
            jobs = [("mark", q, v, "") for _, q, v, _ in make_jobs(questions) if ("free", q["id"], v, "") in answers]
            random.Random(11).shuffle(jobs)
            if marker is None:
                reply = lambda *_: f'{{"correct": "{random.choice(["yes", "partly", "no"])}", "useful": {random.randint(1, 5)}}}'
            else:
                reply = lambda kind, q, v, letter: ask(mark_prompt(q, answers["free", q["id"], v, ""]), marker)
            collect(results / f"{path.stem}-marked-by-{file_name(marker)}.jsonl", jobs, reply, marker)
    except StopAsking as problem:
        print(f"\nStopped. {problem}\nWhat arrived is saved. Run the same command later to continue.")
    except KeyboardInterrupt:
        print("\nStopped. What arrived is saved. Run the same command later to continue.")
    answers = load_replies(path)
    if not answers:
        sys.exit("Nothing saved for this AI yet.")
    marks = {p.stem.split("-marked-by-")[1]: load_replies(p) for p in sorted(results.glob(f"{path.stem}-marked-by-*.jsonl"))}
    print(report(questions, answers, marks, results / f"{path.stem}-hand-marks.csv"))


if __name__ == "__main__":
    main()
