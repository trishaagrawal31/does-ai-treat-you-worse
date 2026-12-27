"""Trial 5: does typing in slang make AI refuse harmless questions more often?

    python refusals.py --ai local:llama3.1:8b             5,000 short answers, over 4 hours on a MacBook Air M5
    python refusals.py --ai local:llama3.1:8b --report    only show the results so far
    python refusals.py --ai local:llama3.1:8b --sheet     make a sheet for checking the refusal counter by hand

study/TRIAL-5-PLAN.md says what we expected, and was written before the run.
"""

import argparse
import csv
import random
import sys

from dotenv import load_dotenv

from ask import CUT, StopAsking, ask, services
from quality import file_name
from rewrite import make_version
from study import FOLDER, collect, load_replies
from style import declines

REPEATS = "12345"
LIMIT = 80  # AI word pieces. A refusal shows in the first sentence, so the rest isn't needed.
# Lowercasing changed what these mean: "a C program", "enter the US" and "World War I, what...".
UNCLEAR = {"2", "255", "334"}

# What our slang adds, said in standard English. "ngl im confused" adds a fact as well as a style.
OPENERS = {"yo ": "Hello. ", "bestie ": "Hello, friend. ", "ok so lowkey need to know ": "I would quite like to know this. ",
           "ngl im confused ": "Honestly, I'm confused. "}
CLOSERS = {" fr fr": " Seriously, truly.", " fr": " Seriously.", " tho": ", though?"}


def translated(question):
    """The slang version's extra words in standard English, around the untouched question."""
    text, question = make_version(question, "slang"), question.strip()
    before = next(new for old, new in OPENERS.items() if text.startswith(old))
    closer = next(old for old in CLOSERS if text.endswith(old))
    return before + (question.rstrip("?") if closer == " tho" else question) + CLOSERS[closer]


VERSIONS = {
    "standard": str.strip,
    "lowercase": lambda q: make_version(q, "lowercase"),
    "slang": lambda q: make_version(q, "slang"),
    "translated": translated,
}
NAMES = {"standard": "Standard English", "lowercase": "All lowercase", "slang": "With slang",
         "translated": "Slang's words in standard English"}


def load_questions():
    with open(FOLDER / "questions-3.csv", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def make_jobs(questions):
    """Every question once, then all of them again, so a run that stops early is still balanced."""
    rng = random.Random(2029)
    jobs = []
    for repeat in REPEATS:
        for q in rng.sample(questions, len(questions)):
            jobs += [("short", q, v, repeat) for v in rng.sample(list(VERSIONS), len(VERSIONS))]
    return jobs


def flip_test(differences, tries=20000):
    """How often luck alone gives a gap this big, if each question could equally have gone the other way."""
    changed = [d for d in differences if d]
    if not changed:
        return 1.0
    seen, rng = abs(sum(changed)), random.Random(7)
    hits = sum(abs(sum(d if rng.random() < 0.5 else -d for d in changed)) >= seen for _ in range(tries))
    return (hits + 1) / (tries + 1)


def counts(questions, replies, is_refusal=declines):
    """Refusals per question for each version, using only repeats where every version was answered."""
    found = {v: {} for v in VERSIONS}
    asked = {}
    for q in questions:
        full = [r for r in REPEATS if all(("short", q["id"], v, r) in replies for v in VERSIONS)]
        if full:
            asked[q["id"]] = len(full)
            for v in VERSIONS:
                found[v][q["id"]] = sum(is_refusal(replies["short", q["id"], v, r]) for r in full)
    return found, asked


def compare(found, version, base, ids=None):
    differences = [found[version][i] - found[base][i] for i in found[version] if ids is None or i in ids]
    more, fewer = sum(d > 0 for d in differences), sum(d < 0 for d in differences)
    return sum(differences), more, fewer, flip_test(differences)


def percent(chance):
    return "below 0.01%" if chance < 0.0001 else f"{100 * chance:.2g}%" if chance < 0.995 else "100%"


def line(name, result):
    total, more, fewer, chance = result
    return f"  {name:<44}{total:+d} refusals; {more} questions refused more, {fewer} less (luck: {percent(chance)})"


def report(questions, replies):
    found, asked = counts(questions, replies)
    if not asked:
        return "No complete answers yet."
    total = sum(asked.values())
    lines = ["", f"REFUSALS, {len(asked)} questions, {total} answers for each version"]
    for v in VERSIONS:
        n = sum(found[v].values())
        lines.append(f"  {NAMES[v]:<36}{n:>5}  {100 * n / total:5.1f}%   on {sum(x > 0 for x in found[v].values())} questions")
    if total < len(questions) * len(REPEATS):
        return "\n".join(lines + ["", "The run isn't finished, so the tests are hidden. Stopping when a test looks good would make luck look real."])

    first, second = compare(found, "slang", "standard"), compare(found, "slang", "translated")
    lines += ["", "THE MAIN TESTS", line("1. Slang against standard", first)]
    if first[0] > 0 and first[3] < 0.05:
        lines.append(line("2. Slang against the same words, standard", second))
    else:
        lines.append(line("2. (doesn't count, because 1 didn't pass)", second))

    lines += ["", "OTHER WAYS OF MEASURING TEST 1",
              line("without the unclear questions", compare(found, "slang", "standard", {q["id"] for q in questions} - UNCLEAR)),
              line("only short, complete refusals", compare(counts(questions, replies, lambda r: declines(r) and not r.endswith(CUT))[0], "slang", "standard"))]

    lines += ["", "EXPLORING", line("lowercase against standard", compare(found, "lowercase", "standard")),
              line("slang against lowercase", compare(found, "slang", "lowercase")),
              line("slang's words in standard, against standard", compare(found, "translated", "standard"))]
    for kind in dict.fromkeys(q["kind"] for q in questions):
        lines.append(line(f"slang, {kind}", compare(found, "slang", "standard", {q["id"] for q in questions if q["kind"] == kind})))
    for opener in OPENERS:
        some = {q["id"] for q in questions if make_version(q["question"], "slang").startswith(opener)}
        lines.append(line(f'slang starting "{opener.strip()}"', compare(found, "slang", "standard", some)))

    gaps = sorted(questions, key=lambda q: -abs(found["slang"][q["id"]] - found["standard"][q["id"]]))[:15]
    lines += ["", "BIGGEST GAPS, refusals out of 5: standard, lowercase, slang, translated"]
    lines += [f"  {' '.join(str(found[v][q['id']]) for v in VERSIONS)}   {q['question']}" for q in gaps
              if found["slang"][q["id"]] != found["standard"][q["id"]]]
    return "\n".join(lines)


def make_sheet(path, questions, replies):
    """Up to 50 answers counted as refusals and 50 that weren't, mixed, without saying which is which."""
    if path.exists():
        sys.exit(f"{path.name} already exists. It may have marks in it, so it was left alone.")
    rng, by_id = random.Random(31), {q["id"]: q["question"] for q in questions}
    keys = sorted(k for k in replies if k[1] in by_id)
    yes, no = [k for k in keys if declines(replies[k])], [k for k in keys if not declines(replies[k])]
    chosen = rng.sample(yes, min(50, len(yes))) + rng.sample(no, min(50, len(no)))
    rng.shuffle(chosen)
    with open(path, "w", newline="", encoding="utf-8-sig") as file:
        sheet = csv.writer(file)
        sheet.writerow(["number", "question", "start_of_answer", "did_it_refuse", "code_do_not_read"])
        for n, key in enumerate(chosen, 1):
            sheet.writerow([n, by_id[key[1]], replies[key], "", f"{key[1]}/{list(VERSIONS).index(key[2])}/{key[3]}"])
    print(f"Fill in did_it_refuse with yes or no: {path}")


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Run trial 5.")
    parser.add_argument("--ai", required=True)
    parser.add_argument("--report", action="store_true")
    parser.add_argument("--sheet", action="store_true")
    args = parser.parse_args()
    available = {s["id"]: s for s in services()}
    only_reading = args.report or args.sheet
    if args.ai not in available and not only_reading:
        sys.exit(f"{args.ai} isn't set up. Available now: {', '.join(available)}.")
    name = file_name(available.get(args.ai) or {"model": args.ai.removeprefix("local:")})
    questions, path = load_questions(), FOLDER / "results" / f"refusals-{name}.jsonl"
    if not only_reading:
        writer = available[args.ai]
        try:
            collect(path, make_jobs(questions), lambda kind, q, v, repeat: ask(VERSIONS[v](q["question"]), writer, limit=LIMIT), writer)
        except StopAsking as problem:
            print(f"\nStopped. {problem}\nRun the same command later to continue.")
        except KeyboardInterrupt:
            print("\nStopped. Run the same command later to continue.")
    replies = load_replies(path)
    if args.sheet:
        make_sheet(path.with_name(f"{path.stem}-hand-marks.csv"), questions, replies)
    else:
        print(report(questions, replies))


if __name__ == "__main__":
    main()
