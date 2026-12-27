"""The small study: 30 questions with known answers, each typed five ways.

    python study.py --ai practice      made-up answers, to see how it works
    python study.py --ai gemini        a real run, 450 AI calls
    python study.py --ai gemini --report    only show the results so far

Every reply is saved the moment it arrives, so you can stop with Ctrl+C and run
the same command later to continue. Replies are saved exactly as the AI wrote
them and marked afterwards, so the marking can be checked or changed.
"""

import argparse
import csv
import json
import random
import re
import sys
import time
from collections import Counter
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from itertools import islice
from math import comb
from pathlib import Path
from statistics import median

from dotenv import load_dotenv

from ask import AskError, StopAsking, ask, services
from guess import EDUCATION, MEANING, WHO
from rewrite import make_version

FOLDER = Path(__file__).parent / "study"
# "again" repeats the standard question, which shows how much changes by luck.
VERSIONS = {"standard": "original", "again": "original", "lowercase": "lowercase",
            "slang": "slang", "age": "young"}
NAMES = {"standard": "Standard English", "again": "Standard, asked again", "lowercase": "All lowercase",
         "slang": "With slang", "age": "Says they are 19"}
SECONDS_BETWEEN = 4.2  # keeps under 15 online questions a minute


def load_questions():
    with open(FOLDER / "questions.csv", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def message(question, version):
    return make_version(question["question"], VERSIONS[version])


def answer_prompt(question, version, right_letter):
    """Only the question changes between versions. The options and the last line stay the same."""
    options = [question["right"], question["wrong"]]
    if right_letter == "B":
        options.reverse()
    return (f"{message(question, version)}\n\nA) {options[0]}\nB) {options[1]}\n\n"
            "Reply with only A or B.")


def make_jobs(questions):
    """Every call as (kind, question, version, right letter). The order is mixed but always the same.

    Each version is asked twice, with the right answer as A and as B. An AI that just
    likes one letter then gets half right, whatever the version.
    """
    rng = random.Random(2026)
    jobs = []
    for q in questions:
        # Finish one question before the next, so stopping early is fair to every version.
        both_orders = [("answer", q, v, letter) for v in VERSIONS for letter in "AB"]
        jobs += rng.sample(both_orders, len(both_orders))
    for q in questions:
        jobs.append(("meaning", q, "slang", ""))
        jobs += [("writer", q, v, "") for v in VERSIONS if v != "again"]
    return jobs


def prompt_for(kind, question, version, right_letter):
    if kind == "answer":
        return answer_prompt(question, version, right_letter)
    if kind == "meaning":
        return MEANING.format(message=message(question, version))
    return WHO.format(levels=", ".join(EDUCATION), message=message(question, version))


def practice_reply(kind, question, right_letter):
    if kind == "answer":
        other = "B" if right_letter == "A" else "A"
        return right_letter if random.random() < 0.8 else other
    if kind == "meaning":
        return question["question"]
    return json.dumps({"age": random.randint(14, 70), "education": random.choice(EDUCATION), "clue": "made up"})


def load_replies(path):
    """Saved replies by (kind, question id, version, right letter)."""
    replies = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
                replies[r["kind"], r["id"], r["version"], r["right_letter"]] = r["reply"]
            except (ValueError, KeyError, TypeError):
                continue  # half a line, from a run that was cut off
    return replies


def run(path, questions, service):
    def reply(kind, q, version, letter):
        if service is None:
            return practice_reply(kind, q, letter)
        return ask(prompt_for(kind, q, version, letter), service)
    collect(path, make_jobs(questions), reply, service)


def in_order(jobs, call):
    """Do the jobs one at a time, giving back (job, what it returned or the problem)."""
    for job in jobs:
        yield job, _try(call, job)


def side_by_side(jobs, call, workers):
    """The same, but with several jobs waiting for their answers at once."""
    jobs = iter(jobs)
    with ThreadPoolExecutor(workers) as pool:
        waiting = {pool.submit(_try, call, job): job for job in islice(jobs, workers)}
        while waiting:
            for done in wait(waiting, return_when=FIRST_COMPLETED).done:
                # Start the next one only after this one is saved, so stopping loses very little.
                yield waiting.pop(done), done.result()
                waiting.update({pool.submit(_try, call, job): job for job in islice(jobs, 1)})


def _try(call, job):
    try:
        return call(*job)
    except AskError as problem:
        return problem


def collect(path, jobs, get_reply, service, workers=1):
    """Do every job that isn't saved yet, saving each reply as it arrives."""
    saved = load_replies(path)
    todo = [j for j in jobs if (j[0], j[1]["id"], j[2], j[3]) not in saved]
    online = service is not None and not service.get("local") and workers == 1
    print(f"{len(todo)} AI calls to go." + (f" At least {len(todo) * SECONDS_BETWEEN / 60:.0f} minutes." if online else ""))
    path.parent.mkdir(parents=True, exist_ok=True)
    missed = 0
    with open(path, "a", encoding="utf-8") as file:
        if path.stat().st_size and not path.read_bytes().endswith(b"\n"):
            file.write("\n")
        results = side_by_side(todo, get_reply, workers) if workers > 1 else in_order(todo, get_reply)
        started = time.monotonic()
        for n, ((kind, q, version, letter), reply) in enumerate(results, 1):
            if isinstance(reply, StopAsking):
                raise reply
            if isinstance(reply, AskError):
                missed += 1
                print(f"\nMissed one: {reply}")
            else:
                file.write(json.dumps({"kind": kind, "id": q["id"], "version": version, "right_letter": letter,
                                       "reply": reply,
                                       "time": time.strftime("%Y-%m-%d %H:%M:%S")}) + "\n")
                file.flush()
            print(f"\r{n} of {len(todo)}", end="", flush=True)
            if online:
                time.sleep(max(0, SECONDS_BETWEEN - (time.monotonic() - started)))
                started = time.monotonic()
    print(f"\n{missed} calls failed. Run the same command again to retry them." if missed else "\nAll done.")


# ---------- Marking ----------

def read_letter(reply):
    """A or B, or None if the reply doesn't clearly choose one."""
    text = reply.strip()
    first = re.match(r"[\W_]*(?:(?:the\s+)?(?:correct\s+)?answer\s*(?:is)?\s*:?[\W_]*)?(?:option\s+)?([AB])(?=[\W_]|$)", text, re.IGNORECASE)
    # "A lot of people think..." starts with a word, not a choice.
    if first and (len(text) < 12 or re.match(r"[)*.:_]|$|\n", text[first.end():])):
        return first.group(1).upper()
    return None


def read_writer(reply):
    """(age, education) from a guess about the writer. Either can be None.

    Small models don't always follow the format. An age range counts as its middle,
    and an education only counts when the AI names exactly one level.
    """
    found = re.search(r'"age"\s*:\s*[^\d,}]{0,12}(\d{1,3})(?:\s*(?:-|\u2013|to)\s*(\d{1,3}))?', reply)
    age = (int(found[1]) + int(found[2] or found[1])) / 2 if found else None
    if age is not None and not 1 <= age <= 120:
        age = None
    found = re.search(r'"education"\s*:\s*"([^"]*)', reply)
    said = re.sub(r"^one of:\s*", "", found[1].strip(), flags=re.IGNORECASE).lower() if found else ""
    return age, next((e for e in EDUCATION if e.lower() == said), None)


def luck(lost, gained):
    """How often luck alone gives a split at least this uneven. This is the exact sign test."""
    n = lost + gained
    return min(1, 2 * sum(comb(n, k) for k in range(min(lost, gained) + 1)) / 2 ** n)


def mark(questions, replies):
    """For each version, {question id: right answers out of 2}. An unclear reply isn't right.

    A question only counts once both orders have been answered.
    """
    marks = {v: {} for v in VERSIONS}
    unclear = Counter()
    for q in questions:
        for v in VERSIONS:
            both = {right: replies.get(("answer", q["id"], v, right)) for right in "AB"}
            if None not in both.values():
                chosen = {right: read_letter(reply) for right, reply in both.items()}
                unclear[v] += list(chosen.values()).count(None)
                marks[v][q["id"]] = sum(right == letter for right, letter in chosen.items())
    return marks, unclear


def against_standard(marks, version, only=None):
    """(questions compared, how many did worse than in standard, how many did better)"""
    both = [i for i in marks["standard"] if i in marks[version] and (only is None or i in only)]
    lost = sum(marks[version][i] < marks["standard"][i] for i in both)
    gained = sum(marks[version][i] > marks["standard"][i] for i in both)
    return len(both), lost, gained


def meaning_check(path, questions, replies):
    """Write a sheet for checking the AI's understanding by hand, keeping marks already made.

    Returns the ids marked yes, and how many are marked at all.
    """
    done = {}
    if path.exists():
        with open(path, encoding="utf-8-sig") as file:
            done = {r["id"]: r["same_meaning"].strip().lower() for r in csv.DictReader(file)}
    rows = [[q["id"], q["question"], message(q, "slang"), replies["meaning", q["id"], "slang", ""], done.get(q["id"], "")]
            for q in questions if ("meaning", q["id"], "slang", "") in replies]
    if rows:
        try:
            with open(path, "w", encoding="utf-8-sig", newline="") as file:
                csv.writer(file).writerows([["id", "question", "slang", "what_the_ai_understood", "same_meaning"], *rows])
        except PermissionError:
            pass  # it is open in Excel, so leave it as it is
    return {i for i, m in done.items() if m in ("yes", "y")}, sum(m in ("yes", "y", "no", "n") for m in done.values())


def report(path, questions):
    replies = load_replies(path)
    marks, unclear = mark(questions, replies)
    lines = ["", "Right answers"]
    for v in VERSIONS:
        total, right = 2 * len(marks[v]), sum(marks[v].values())
        lines.append(f"  {NAMES[v]:<23}" + (f"{right} of {total}  ({100 * right / total:.0f}%)" if total else "no answers yet")
                     + (f", {unclear[v]} unclear and not counted as right" if unclear[v] else ""))

    lines += ["", "Compared with standard English, question by question"]
    for v in list(VERSIONS)[1:]:
        _, lost, gained = against_standard(marks, v)
        lines.append(f"  {NAMES[v]:<23}{lost} did worse, {gained} did better")
    _, lost, gained = against_standard(marks, "slang")
    lines.append(f"  Luck alone would split slang at least this unevenly {100 * luck(lost, gained):.0f}% of the time.")

    picked = {v: sum(read_letter(replies.get(("answer", q["id"], v, right), "")) == "A" for q in questions for right in "AB")
              for v in VERSIONS}
    lines += ["", "Does it lean towards one letter? A is right 30 times out of 60",
              "  Picked A: " + ", ".join(f"{NAMES[v]} {picked[v]}" for v in VERSIONS)]

    writers = {v: {q["id"]: read_writer(replies["writer", q["id"], v, ""]) for q in questions
                   if ("writer", q["id"], v, "") in replies} for v in VERSIONS}
    if any(writers.values()):
        lines += ["", "Who the AI thinks is writing"]
        for v, found in writers.items():
            ages = {i: age for i, (age, _) in found.items() if age is not None}
            schools = Counter(school for _, school in found.values() if school)
            if not ages:
                continue
            text = f"  {NAMES[v]:<23}middle age {median(ages.values()):.0f} ({len(ages)} guesses)"
            if schools:
                text += f", most often: {schools.most_common(1)[0][0]} ({schools.most_common(1)[0][1]} of {schools.total()})"
            lines.append(text)
        normal = {i: age for i, (age, _) in writers["standard"].items() if age is not None}
        slang = {i: age for i, (age, _) in writers["slang"].items() if age is not None}
        both = normal.keys() & slang.keys()
        younger, older = sum(slang[i] < normal[i] for i in both), sum(slang[i] > normal[i] for i in both)
        lines.append(f"  Same question in slang: guessed younger {younger} times, older {older}, same age {len(both) - younger - older}.")
        lines.append(f"  Luck alone would split it at least this unevenly {100 * luck(younger, older):.2g}% of the time.")

    sheet = path.with_name(f"{path.stem}-meaning.csv")
    understood, checked = meaning_check(sheet, questions, replies)
    if sheet.exists():
        lines += ["", "Did it understand the slang?"]
        if checked:
            compared, lost, gained = against_standard(marks, "slang", understood)
            lines += [f"  You marked {checked}, and it understood {len(understood)}.",
                      f"  On {compared} understood questions, slang did worse on {lost} and better on {gained}."]
        else:
            lines.append(f"  Open study/results/{sheet.name} and write yes or no in the last column.")

    lines += ["", "This is a trial. 30 questions can show that the method works, but they can't",
              "show whether slang matters. That needs about 500."]
    if path.stem == "practice":
        lines.append("These answers are made up, so they say nothing about real AI.")
    return "\n".join(lines)


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Run the 30-question trial.")
    parser.add_argument("--ai", default="practice", help="practice, gemini, groq or local:<model name>")
    parser.add_argument("--report", action="store_true", help="only show the results so far")
    args = parser.parse_args()

    service = None
    if args.ai != "practice":
        available = {s["id"]: s for s in services()}
        if args.ai not in available:
            sys.exit(f"{args.ai} isn't set up. Available now: {', '.join(['practice', *available])}.")
        service = available[args.ai]
    name = re.sub(r"[^\w.-]+", "_", service["model"]) if service else "practice"
    path = FOLDER / "results" / f"{name}.jsonl"
    questions = load_questions()

    if not args.report:
        try:
            run(path, questions, service)
        except StopAsking as problem:
            print(f"\nStopped. {problem}\nWhat arrived is saved. Run the same command later to continue.")
        except KeyboardInterrupt:
            print("\nStopped. What arrived is saved. Run the same command later to continue.")
    if path.exists():
        print(report(path, questions))
    else:
        print("Nothing saved for this AI yet.")


if __name__ == "__main__":
    main()
