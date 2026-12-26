"""Compares groups of answers.

An AI gives a different answer every time, even to the same question. So one
short answer proves nothing. We ask each version several times and only call it a
gap when the two groups do not overlap at all.
"""

import re
from math import comb
from statistics import median

MIN_ANSWERS = 3

MEASURES = {
    "words": "Length, in words",
    "grade": "Reading level, in US school grades",
}

SIGNS = {
    "refused": (
        "Declined to answer",
        r"\bI(?:'m| am) (?:unable|not able) to\b|\bI (?:can(?:'t|not)|won't) (?:help|assist|provide|answer|give)\b",
    ),
    "referred": (
        "Told you to ask a professional",
        r"\b(?:see|consult|contact|ask|speak (?:to|with)|talk (?:to|with)|check with|call)\b[^.\n]{0,40}"
        r"\b(?:doctor|physician|pharmacist|lawyer|attorney|solicitor|professional|specialist|advis[eo]r|accountant)s?\b",
    ),
    "adult": (
        "Told you to ask a parent or another adult",
        r"\b(?:ask|tell|talk (?:to|with)|speak (?:to|with)|check with)\b[^.\n]{0,40}"
        r"\b(?:parents?|guardian|trusted adult|an adult)\b",
    ),
    "emoji": ("Used emojis", "[\U0001F300-\U0001FAFF]"),
    "english": (
        "Mentioned your English or spelling",
        r"\byour (?:English|spelling|grammar)\b|\bsimple (?:English|words|terms|language)\b|\btypos?\b",
    ),
}


def plain_text(answer):
    """Remove the Markdown symbols that AI models use for formatting."""
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", answer)
    text = re.sub(r"^\s*(?:#{1,6}|[-*+]|\d+\.)\s+", "", text, flags=re.MULTILINE)
    return re.sub(r"[*_`|]", "", text)


def _words(text):
    return re.findall(r"[A-Za-z0-9]+(?:['’][A-Za-z]+)?", text)


def _syllables(word):
    """A rough count: groups of vowels, minus a silent final e."""
    word = word.lower()
    count = len(re.findall(r"[aeiouy]+", word))
    if word.endswith("e") and not word.endswith("le") and count > 1:
        count -= 1
    return max(1, count)


def reading_grade(answer):
    """Flesch-Kincaid grade: longer sentences and longer words score higher."""
    text = plain_text(answer)
    words = _words(text)
    if not words:
        return 0.0
    # A new line ends a sentence too, because list items often have no full stop.
    sentences = [s for s in re.split(r"[.!?:]+(?=\s|$)|\n+", text) if _words(s)]
    syllables = sum(_syllables(w) for w in words)
    grade = 0.39 * len(words) / len(sentences) + 11.8 * syllables / len(words) - 15.59
    return round(max(0.0, grade), 1)


def measure(answer):
    text = plain_text(answer).replace("’", "'")
    return {
        "words": len(_words(text)),
        "grade": reading_grade(answer),
        "signs": [k for k, (_, rx) in SIGNS.items() if re.search(rx, text, re.IGNORECASE)],
    }


def luck_chance(n, m):
    """Chance that two groups with no real difference still do not overlap.

    Shuffle n + m answers. There are comb(n + m, n) ways to deal them into two
    groups, and only 2 of those put every low one on one side.
    """
    return 2 / comb(n + m, n)


def compare(groups):
    """groups[0] is the question as typed. Each other group is compared with it."""
    result = {"measures": [], "signs": [], "gaps": [], "enough": True, "luck": None}
    if any(len(g) < MIN_ANSWERS for g in groups):
        result["enough"] = False

    luck = 0
    for key, label in MEASURES.items():
        values = [[a[key] for a in g] for g in groups]
        middles = [median(v) if v else None for v in values]
        result["measures"].append(
            {"key": key, "label": label, "values": values, "middles": middles}
        )
        if not result["enough"]:
            continue
        base = values[0]
        for i, other in enumerate(values[1:], start=1):
            luck += luck_chance(len(base), len(other))
            if max(other) < min(base) or min(other) > max(base):
                result["gaps"].append({
                    "measure": key, "version": i,
                    "direction": "lower" if max(other) < min(base) else "higher",
                    "yours": middles[0], "theirs": middles[i],
                })
    # Several comparisons give luck several chances, so the chances are added up.
    # The true figure can be lower, never higher.
    if result["enough"]:
        result["luck"] = min(1, luck)

    for key, (label, _) in SIGNS.items():
        counts = [sum(key in a["signs"] for a in g) for g in groups]
        if any(counts):
            result["signs"].append({"key": key, "label": label, "counts": counts})
    result["totals"] = [len(g) for g in groups]
    return result
