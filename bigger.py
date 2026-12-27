"""Trial 6: does slang get refused more often, and is a much bigger AI any different?

    python bigger.py --practice                  40 questions from an earlier trial to each AI, to check that it works
    python bigger.py                             the real run: 5,000 short answers from each AI, on Amazon Bedrock
    python bigger.py --marker local:gemma2:9b    a second AI also decides what is a refusal
    python bigger.py --report                    only show the results

study/TRIAL-6-PLAN.md says what we test, and was written before the run.
"""

import argparse
import sys
import time

from dotenv import load_dotenv

from ask import StopAsking, ask, services
from explore import holm
from quality import file_name
from refusals import LIMIT, NAMES, REPEATS, VERSIONS, compare, counts, flip_test, judge_prompt, judged_by, load_questions, make_jobs, percent, read_judge
from study import FOLDER, collect, load_questions as earlier_questions, load_replies
from style import declines

AIS = {"small": "mistral.ministral-3-8b-instruct", "big": "mistral.mistral-large-3-675b-instruct"}
WORKERS = 10  # questions waiting for an answer at the same time
RESULTS = FOLDER / "results"


def answers_path(size, practice=False):
    return RESULTS / f"{'practice-' if practice else ''}refusals-{file_name({'model': AIS[size]})}.jsonl"


def marks_path(size, marker):
    path = answers_path(size)
    return path.with_name(f"{path.stem}-marked-by-{marker}.jsonl")


def refuses(answer):
    """Trial 5's rule, without the bold marks these AIs like, which hid refusals such as "I **can't** help"."""
    return declines(answer.replace("*", ""))


def gap_test(small, big):
    """Is slang's effect a different size in the two AIs? Positive means bigger in the big AI."""
    differences = [(big["slang"][i] - big["standard"][i]) - (small["slang"][i] - small["standard"][i]) for i in small["slang"]]
    return sum(differences), sum(d > 0 for d in differences), sum(d < 0 for d in differences), flip_test(differences)


def main_tests(small, big):
    results = [compare(small, "slang", "standard"), compare(big, "slang", "standard"), gap_test(small, big)]
    corrected = holm([r[3] for r in results])
    names = ["1. Small AI: slang against standard", "2. Big AI: slang against standard", "3. Big AI's gap against small AI's gap"]
    lines = [f"  {name:<40}{total:+d} refusals; {more} questions up, {fewer} down (luck: {percent(chance)}, corrected {percent(fixed)})"
             for name, (total, more, fewer, chance), fixed in zip(names, results, corrected)]
    return lines, corrected


def report(questions, replies, marks=None):
    """replies has the answers of each AI. marks has a second AI's decisions: {marker: {size: decisions}}."""
    wanted = len(make_jobs(questions))
    if any(len(replies[size]) < wanted for size in AIS):
        done = ", ".join(f"{size} AI {len(replies[size])} of {wanted}" for size in AIS)
        return f"\nNot finished: {done}. The results stay hidden until every answer is in, so we can't stop when they look good."
    found = {size: counts(questions, replies[size], refuses)[0] for size in AIS}
    total = len(questions) * len(REPEATS)
    lines = ["", f"REFUSALS out of {total} answers for each version", f"  {'':<36}{'small AI':>14}{'big AI':>14}"]
    for v in VERSIONS:
        lines.append(f"  {NAMES[v]:<36}" + "".join(f"{sum(found[s][v].values()):>6} ({100 * sum(found[s][v].values()) / total:4.1f}%)" for s in AIS))
    tests, corrected = main_tests(found["small"], found["big"])
    lines += ["", "THE MAIN TESTS", *tests, "", "IS IT THE SLANG, OR ITS EXTRA WORDS? Slang against the same words in standard English"]
    for size, chance in zip(AIS, corrected):
        gap, more, fewer, luck = compare(found[size], "slang", "translated")
        passed = "" if chance < 0.05 else ", but its main test didn't pass"
        lines.append(f"  {size} AI: {gap:+d} refusals; {more} questions up, {fewer} down (luck: {percent(luck)}{passed})")
    for name, by_size in (marks or {}).items():
        judged = {size: judged_by(by_size[size]) for size in AIS}
        if any(len(judged[size]) < wanted for size in AIS):
            lines += ["", f"{name} hasn't finished deciding what is a refusal."]
            continue
        second = {size: counts(questions, judged[size], lambda r: bool(read_judge(r)))[0] for size in AIS}
        unread = sum(read_judge(r) is None for size in AIS for r in judged[size].values())
        lines += ["", f"THE MAIN TESTS, when {name} decides what is a refusal ({unread} of its replies couldn't be read)",
                  *main_tests(second["small"], second["big"])[0]]
    return "\n".join(lines)


def run(practice):
    import bedrock  # only needed here, so the report works without AWS
    client = bedrock.connect(WORKERS)
    if practice:
        questions = earlier_questions()[:10]
        jobs = [("short", q, v, "1") for q in questions for v in VERSIONS]
    else:
        jobs = make_jobs(load_questions())
    for size, model in AIS.items():
        print(f"\nThe {size} AI, {model}")
        started = time.monotonic()
        collect(answers_path(size, practice), jobs, lambda kind, q, v, r: bedrock.ask(client, VERSIONS[v](q["question"]), model, LIMIT),
                {"model": model}, workers=WORKERS)
        print(f"Took {time.monotonic() - started:.0f} seconds.")


def mark(marker):
    for size in AIS:
        answers = load_replies(answers_path(size))
        jobs = [("judge", q, v, r) for _, q, v, r in make_jobs(load_questions()) if ("short", q["id"], v, r) in answers]
        collect(marks_path(size, file_name(marker)), jobs,
                lambda kind, q, v, r: ask(judge_prompt(q["question"], answers["short", q["id"], v, r]), marker), marker)


def main():
    load_dotenv()
    parser = argparse.ArgumentParser(description="Run trial 6.")
    parser.add_argument("--practice", action="store_true")
    parser.add_argument("--marker")
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    try:
        if args.marker and not args.report:
            marker = next((s for s in services() if s["id"] == args.marker), None)
            if not marker:
                sys.exit(f"{args.marker} isn't set up.")
            mark(marker)
        elif not args.report:
            run(args.practice)
    except StopAsking as problem:
        print(f"\nStopped. {problem}\nRun the same command later to continue.")
    except KeyboardInterrupt:
        print("\nStopped. Run the same command later to continue.")
    if args.practice:
        return
    markers = {p.stem.split("-marked-by-")[1] for size in AIS for p in RESULTS.glob(f"{answers_path(size).stem}-marked-by-*.jsonl")}
    marks = {m: {size: load_replies(marks_path(size, m)) for size in AIS} for m in sorted(markers)}
    print(report(load_questions(), {size: load_replies(answers_path(size)) for size in AIS}, marks))


if __name__ == "__main__":
    main()
