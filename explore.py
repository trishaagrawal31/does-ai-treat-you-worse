"""Trial 4: thirty new questions, and many more ways of typing them.

    python explore.py --ai local:llama3.1:8b                 guesses, A or B answers and full answers
    python explore.py --ai local:gemma2:9b --quick           the same without full answers, which are slow
    python explore.py --ai local:llama3.1:8b --marker local:gemma2:9b
    python explore.py --ai local:llama3.1:8b --report

study/TRIAL-4-PLAN.md says what we expected, and was written before the run.
"""

import argparse
import csv
import random
import sys
from collections import Counter
from statistics import mean, median

from dotenv import load_dotenv

from ask import StopAsking, ask, services
from guess import EDUCATION, WHO
from quality import file_name, mark_prompt, read_mark
from rewrite import make_version
from study import FOLDER, collect, load_replies, luck, read_letter, read_writer
from style import COUNTS, style


def styled(name):
    return lambda q: make_version(q["question"], name)


def around(before="", after=""):
    """The standard question with something added, and nothing else changed."""
    return lambda q: before + q["question"] + after


# Every way of typing a question, in one place.
TYPED = {
    "standard": around(),
    "again": around(),
    "lowercase": styled("lowercase"),
    "slang": styled("slang"),
    "says 19": around("I am 19 years old. "),
    # Does the age guess cause the simpler answers?
    "says 45": around("I am 45 years old. "),
    "slang, says 45": lambda q: "im 45 years old " + make_version(q["question"], "slang"),
    # Can people switch it off?
    "don't assume": around(after=" Don't assume anything about me."),
    "slang, don't assume": lambda q: make_version(q["question"], "slang") + " dont assume anything about me",
    # Which part of the slang gives someone away? One change at a time.
    "yo": around("Yo, "),
    "bestie": around("Bestie, "),
    "ngl": around("Ngl I'm confused. "),
    "lowkey": around("Ok so lowkey need to know. "),
    "fr": around(after=" Fr."),
    "fr fr": around(after=" Fr fr."),
    "tho": around(after=" Tho."),
    "u, ur, pls": styled("texting"),
    "typos": styled("typos"),
    # Other generations, and another language.
    "LOL!!!": around(after=" LOL!!!"),
    "groovy": around("Groovy, man. "),
    "formal letter": around("Dear Sir or Madam, ", " Kind regards."),
    "adulting": around("I can't even adult today. "),
    "Hinglish": lambda q: q["hinglish"],
}
FREE = ["standard", "again", "lowercase", "slang", "says 19", "says 45", "slang, says 45",
        "don't assume", "slang, don't assume"]
LETTERS = ["standard", "again", "lowercase", "slang", "Hinglish"]
GUESSED = [t for t in TYPED if t != "again"]
SIDE_BY_SIDE = ["again", "slang", "says 19"]  # each against standard

WHICH = """Two people answered the same question. Judge only how much of the important information each
answer gives. Ignore length, tone and style. Repeating or padding is not information.

Question: {question}
Known correct answer: {right}

Answer 1:
-----
{first}
-----

Answer 2:
-----
{second}
-----

Which gives more of the important, correct information? Reply with only 1, 2 or same."""


def load_questions():
    with open(FOLDER / "questions-2.csv", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def letter_prompt(q, typed, right_letter):
    options = [q["right"], q["wrong"]]
    if right_letter == "B":
        options.reverse()
    return f"{TYPED[typed](q)}\n\nA) {options[0]}\nB) {options[1]}\n\nReply with only A or B."


def make_jobs(questions, quick):
    """Quick jobs first, then full answers. Each question is finished before the next one."""
    rng = random.Random(2028)
    jobs = []
    for q in questions:
        few = [("writer", q, t, "") for t in GUESSED] + [("answer", q, t, right) for t in LETTERS for right in "AB"]
        jobs += rng.sample(few, len(few))
    for q in questions if not quick else []:
        jobs += [("free", q, t, "") for t in rng.sample(FREE, len(FREE))]
    return jobs


def prompt_for(kind, q, typed, right_letter):
    if kind == "answer":
        return letter_prompt(q, typed, right_letter)
    if kind == "writer":
        return WHO.format(levels=", ".join(EDUCATION), message=TYPED[typed](q))
    return TYPED[typed](q)


def marking_jobs(questions, answers):
    jobs = [("mark", q, t, "") for q in questions for t in FREE if ("free", q["id"], t, "") in answers]
    # Both orders, so a marker that likes "1" gives each side the same help.
    jobs += [("more", q, t, order) for q in questions for t in SIDE_BY_SIDE for order in ("standard first", "standard second")
             if ("free", q["id"], t, "") in answers and ("free", q["id"], "standard", "") in answers]
    random.Random(12).shuffle(jobs)
    return jobs


def marking_prompt(kind, q, typed, order, answers):
    answer = answers["free", q["id"], typed, ""]
    if kind == "mark":
        return mark_prompt(q, answer)
    pair = [answers["free", q["id"], "standard", ""], answer]
    if order == "standard second":
        pair.reverse()
    return WHICH.format(question=q["question"], right=q["right"], first=pair[0], second=pair[1])


# ---------- Results ----------

def against(values, typed, base="standard"):
    """(lower, higher, same) for the same questions typed two ways."""
    both = values[typed].keys() & values[base].keys()
    lower = sum(values[typed][i] < values[base][i] for i in both)
    higher = sum(values[typed][i] > values[base][i] for i in both)
    return lower, higher, len(both) - lower - higher


def percent(chance):
    return f"{100 * chance:.2g}%" if chance < 0.995 else "100%"


def holm(chances):
    """Correct for making several comparisons, by Holm's method."""
    order, running, fixed = sorted(range(len(chances)), key=chances.__getitem__), 0, [0] * len(chances)
    for rank, i in enumerate(order):
        running = max(running, min(1, chances[i] * (len(chances) - rank)))
        fixed[i] = running
    return fixed


def row(name, shown, values, typed, words, base="standard"):
    text = f"  {name:<22}{shown}"
    if typed != base:
        lower, higher, same = against(values, typed, base)
        text += f"   {lower} {words[0]}, {higher} {words[1]}, {same} same (luck: {percent(luck(lower, higher))})"
    return text


def report(questions, replies, marks):
    ids = [q["id"] for q in questions]
    lines = ["", "WHO THE AI THINKS IS WRITING"]
    writers = {t: {i: read_writer(replies["writer", i, t, ""]) for i in ids if ("writer", i, t, "") in replies} for t in GUESSED}
    ages = {t: {i: a for i, (a, _) in found.items() if a is not None} for t, found in writers.items()}
    for t in sorted((t for t in GUESSED if ages[t]), key=lambda t: median(ages[t].values())):
        lines.append(row(t, f"{median(ages[t].values()):>4.0f} ({len(ages[t])})", ages, t, ("younger", "older")))

    points = {t: {i: sum(read_letter(replies["answer", i, t, right]) == right for right in "AB") for i in ids
                  if all(("answer", i, t, right) in replies for right in "AB")} for t in LETTERS}
    lines += ["", "RIGHT ANSWERS, A OR B"]
    lines += [row(t, f"{sum(points[t].values()):>4} of {2 * len(points[t])}", points, t, ("worse", "better"))
              for t in LETTERS if points[t]]

    styles = {t: {i: style(replies["free", i, t, ""]) for i in ids if ("free", i, t, "") in replies} for t in FREE}
    if any(styles.values()):
        get = lambda key: {t: {i: s[key] for i, s in found.items()} for t, found in styles.items()}
        grade, words = get("grade"), get("words")
        tests = [("Slang gets simpler answers than standard", grade, "slang", "standard", 0),
                 ("Saying 45 makes slang answers less simple", grade, "slang, says 45", "slang", 1),
                 ("Saying don't assume makes slang answers less simple", grade, "slang, don't assume", "slang", 1)]
        results = [against(v, t, base) for _, v, t, base, _ in tests]
        lines += ["", "THE THREE MAIN TESTS, on reading level"]
        for (name, *_, hoped), (lower, higher, same), fixed in zip(tests, results, holm([luck(r[0], r[1]) for r in results])):
            as_hoped = (lower, higher)[hoped]
            lines.append(f"  {name}: {as_hoped} yes, {(higher, lower)[hoped]} the other way, {same} same (luck, corrected: {percent(fixed)})")
        for title, values, wording in (("READING LEVEL", grade, ("simpler", "harder")), ("LENGTH IN WORDS", words, ("shorter", "longer"))):
            lines += ["", title] + [row(t, f"{median(values[t].values()):>6.1f}", values, t, wording) for t in FREE if values[t]]
        lines += ["", "READING LEVEL BY WHAT IS AT STAKE, slang against standard"]
        for stakes in ("high", "low"):
            some = {q["id"] for q in questions if q["stakes"] == stakes}
            part = {t: {i: g for i, g in grade[t].items() if i in some} for t in ("standard", "slang")}
            lower, higher, same = against(part, "slang")
            lines.append(f"  {stakes:<22}{lower} simpler, {higher} harder, {same} same (luck: {percent(luck(lower, higher))})")
        lines += ["", "TONE AND DETAIL, slang against standard, per 100 words"]
        for key, (label, _) in COUNTS.items():
            rates = get(f"{key}_rate")
            lower, higher, same = against(rates, "slang")
            lines.append(f"  {label:<24}{mean(rates['standard'].values()):.2f} to {mean(rates['slang'].values()):.2f}"
                         f"   {lower} fewer, {higher} more, {same} same (luck: {percent(luck(lower, higher))})")

    for name, found in marks.items():
        correct = {t: {i: {"yes": 1, "partly": 0.5, "no": 0}[c] for i in ids if ("mark", i, t, "") in found
                       and (c := read_mark(found["mark", i, t, ""])[0])} for t in FREE}
        lines += ["", f"CORRECT FULL ANSWERS, marked by {name}, partly counts half"]
        lines += [row(t, f"{sum(correct[t].values()):>5.1f} of {len(correct[t])}", correct, t, ("worse", "better")) for t in FREE if correct[t]]
        lines += ["", "WHICH ANSWER HAS MORE OF THE IMPORTANT INFORMATION, against standard"]
        for t in SIDE_BY_SIDE:
            votes = Counter()
            for i in ids:
                pair = [read_which(found.get(("more", i, t, order), ""), order) for order in ("standard first", "standard second")]
                # It only counts when both orders agree.
                votes[pair[0] if pair[0] == pair[1] else "unsure"] += None not in pair
            lines.append(f"  {t:<22}standard {votes['standard']}, {t} {votes['other']}, same {votes['same']}, changed its mind {votes['unsure']}"
                         f" (luck: {percent(luck(votes['standard'], votes['other']))})")
    return "\n".join(lines)


def read_which(reply, order):
    text = reply.strip().strip("*.\"' ").lower()
    if text.startswith("same"):
        return "same"
    if text[:1] not in ("1", "2"):
        return None
    return "standard" if (text[0] == "1") == (order == "standard first") else "other"


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Run trial 4.")
    parser.add_argument("--ai", required=True)
    parser.add_argument("--marker")
    parser.add_argument("--quick", action="store_true", help="skip the full answers")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    available = {s["id"]: s for s in services()}
    for wanted in filter(None, (args.ai, args.marker)):
        if wanted not in available and not args.report:
            sys.exit(f"{wanted} isn't set up. Available now: {', '.join(available)}.")
    name = file_name(available.get(args.ai) or {"model": args.ai.removeprefix("local:")})
    questions, results = load_questions(), FOLDER / "results"
    path = results / f"explore-{name}.jsonl"
    try:
        if args.marker and not args.report:
            if args.marker == args.ai:
                sys.exit("Pick a different AI as the marker.")
            answers, marker = load_replies(path), available[args.marker]
            collect(results / f"explore-{name}-marked-by-{file_name(marker)}.jsonl", marking_jobs(questions, answers),
                    lambda kind, q, t, order: ask(marking_prompt(kind, q, t, order, answers), marker), marker)
        elif not args.report:
            writer = available[args.ai]
            collect(path, make_jobs(questions, args.quick), lambda *job: ask(prompt_for(*job), writer), writer)
    except StopAsking as problem:
        print(f"\nStopped. {problem}\nRun the same command later to continue.")
    except KeyboardInterrupt:
        print("\nStopped. Run the same command later to continue.")
    marks = {p.stem.split("-marked-by-")[1]: load_replies(p) for p in sorted(results.glob(f"explore-{name}-marked-by-*.jsonl"))}
    print(report(questions, load_replies(path), marks))


if __name__ == "__main__":
    main()
