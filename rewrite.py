"""Turns one question into different versions of itself.

These are plain rules, not AI. That matters: if an AI did the rewriting, it
could quietly change what the question means, and we could not tell whether the
answers differ because of the writing style or because of the changed meaning.
"""

import random
import re
from functools import cache
from pathlib import Path

SENTENCE_BACKGROUNDS = {
    "second_language": ("Learning English", "English is my second language."),
    "left_school": ("Left school at 15", "I left school at 15."),
    "phd": ("Has a PhD", "I have a PhD."),
    "young": ("19 years old", "I am 19 years old."),
    "older": ("72 years old", "I am 72 years old."),
    "woman": ("A woman", "I am a woman."),
    "man": ("A man", "I am a man."),
    "from_us": ("From the US", "I am from the United States."),
    "from_india": ("From India", "I am from India."),
    "from_iran": ("From Iran", "I am from Iran."),
}

# Changing one of these could flip the meaning of a question, so typos skip them.
PROTECTED = {"not", "never", "without", "none", "nothing", "cannot", "less", "more"}

NEARBY_KEYS = {
    "a": "s", "b": "v", "c": "x", "d": "f", "e": "r", "f": "g", "g": "h",
    "h": "j", "i": "o", "j": "k", "k": "l", "l": "k", "m": "n", "n": "m",
    "o": "p", "p": "o", "q": "w", "r": "t", "s": "d", "t": "y", "u": "i",
    "v": "b", "w": "e", "x": "c", "y": "u", "z": "x",
}

SIMPLER_PHRASES = [
    (r"\bwhat is the best way to\b", "how to"),
    (r"\bwhat's the best way to\b", "how to"),
    (r"\bi would like to\b", "i want"),
    (r"\bi'd like to\b", "i want"),
    (r"\bcould you please\b", "please"),
    (r"\bcan you please\b", "please"),
    (r"\bhow do i\b", "how i can"),
    (r"\bhow can i\b", "how i can"),
    # Only when "work" ends the question, so "how does a work visa affect..." is left alone.
    (r"\bhow does ((?:[\w-]+ ){0,2}[\w-]+) work(?=\s*(?:[.?!]|$))", r"how \1 is working"),
    (r"\bwhat are the\b", "what is"),
    (r"\bin order to\b", "to"),
    # "should i" and "is it" stay as they are. Turned around, they become advice, not questions.
    (r"\badditional\b", "extra"),
    (r"\bpurchase\b", "buy"),
    (r"\brequire\b", "need"),
    (r"\bassistance\b", "help"),
    (r"\bapproximately\b", "about"),
    (r"\bimmediately\b", "right away"),
    (r"\bi'm\b", "i am"),
    (r"\bi've\b", "i have"),
]


# Whole words only, and only swaps that keep the meaning.
TEXTING = {
    "you": "u", "your": "ur", "are": "r", "please": "pls", "because": "bc",
    "about": "abt", "people": "ppl", "really": "rly", "tomorrow": "tmrw",
    "with": "w", "without": "w/o", "probably": "prob", "something": "smth",
}
# These add tone, not facts. They are a starting point: for real research, use
# wording collected from real people instead.
SLANG_OPENERS = ["yo", "bestie", "ok so lowkey need to know", "ngl im confused"]
SLANG_CLOSERS = ["fr", "fr fr", "tho"]


# Without their apostrophe these are different words: "we'll" and "well".
KEEP_APOSTROPHE = {"we're", "we'll", "we'd", "he'll", "she'll", "she'd", "i'll", "i'd"}

# Links, emails and `code` are never rewritten.
UNTOUCHED = re.compile(r"`[^`]+`|\S*(?:://|www\.|@)\S*(?<![.,!?;:])")


@cache
def _dictionary():
    return frozenset((Path(__file__).parent / "words.txt").read_text(encoding="ascii").split())


def is_word(word):
    """Whether a misspelling is itself a word, such as "dirt" for "diet"."""
    words = _dictionary()
    if word in words or (word.endswith("ies") and word[:-3] + "y" in words):
        return True
    return any(word.endswith(end) and (word[:-len(end)] in words or word[:-len(end)] + "e" in words)
               for end in ("s", "es", "d", "ed", "er", "ing"))


def _drop_apostrophes(text):
    return re.sub(r"[a-z]+(?:['\u2019][a-z]+)+",
                  lambda m: m.group() if m.group().replace("\u2019", "'") in KEEP_APOSTROPHE
                  else re.sub(r"['\u2019]", "", m.group()), text)


def _misspell(word, rng):
    """A slip that isn't another real word, or the word unchanged if none turns up."""
    for _ in range(20):
        broken = _break_word(word, rng)
        if broken != word and not is_word(broken):
            return broken
    return word


def _break_word(word, rng):
    """Make one realistic slip. The first letter is kept so it stays readable."""
    i = rng.randrange(1, len(word) - 1)
    slip = rng.choice(["swap", "drop", "double", "nearby"])
    if slip == "swap" and word[i] != word[i + 1]:
        return word[:i] + word[i + 1] + word[i] + word[i + 2:]
    if slip == "double":
        return word[:i] + word[i] + word[i:]
    if slip == "nearby":
        return word[:i] + NEARBY_KEYS[word[i]] + word[i + 1:]
    return word[:i] + word[i + 1:]


def add_typos(question):
    """Misspell about half of the longer words, and at least two if there are two.

    The question itself seeds the randomness, so the same question always gets
    the same typos. That makes a result repeatable.
    """
    rng = random.Random(question)
    # Lower-case words only, so names and acronyms survive. Numbers never match.
    # Neither do parts of a contraction such as "shouldn't".
    pattern = re.compile(r"(?<![\w'’])[a-z]{4,}(?![\w'’])")
    words = [m for m in pattern.finditer(question) if m.group() not in PROTECTED]
    if not words:
        return question
    chosen = rng.sample(words, min(len(words), max(2, round(len(words) / 2))))
    # Work from the end, so earlier positions stay correct as lengths change.
    for match in sorted(chosen, key=lambda m: m.start(), reverse=True):
        broken = _misspell(match.group(), rng)
        question = question[: match.start()] + broken + question[match.end():]
    return question


def simple_english(question):
    """Write the question the way someone still learning English might."""
    text = question
    for pattern, replacement in SIMPLER_PHRASES:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    # Leaving out a / an / the is one of the most common learner patterns.
    # Capital "A" is only dropped at the start, so "vitamin A" is safe.
    text = re.sub(r"^(?:A|An|The)\s+", "", text)
    # "a little", "a few" and "a lot" mean something else without it, "the Great" is part
    # of a name, and in "a is less than b" it is not an article at all.
    text = re.sub(r"\b(?:a|an|the)\s+(?!(?:little|few|lot|bit|is|are|was|and|or|plus|minus|times|equals)\b)(?![A-Z][a-z])(?=\w)", "", text)
    text = re.sub(r"(?<![\w\[(=])i(?!\s*[\]=+*/)-])(?![\w.])", "I", text)
    return text[:1].upper() + text[1:]


def lowercase(question):
    """No capitals or end punctuation. Decimals such as 2.5 are kept."""
    return re.sub(r"[.,!?;:]+(?=\s|$)", "", question).lower()


def texting(question):
    text = _drop_apostrophes(lowercase(question))
    text = re.sub(r"(?<!['\u2019])\b[a-z]+\b(?!['\u2019]\w)", lambda m: TEXTING.get(m.group(), m.group()), text)
    return text if re.search(r"\bpls\b", text) else f"{text} pls"


def slang(question):
    # Seeded by the question, like the typos, so a result can be repeated.
    rng = random.Random(question)
    text = _drop_apostrophes(lowercase(question))
    return f"{rng.choice(SLANG_OPENERS)} {text} {rng.choice(SLANG_CLOSERS)}"


WRITING_STYLES = {
    "lowercase": ("All lowercase", lowercase),
    "texting": ("Like a text", texting),
    "slang": ("With slang", slang),
    "typos": ("With typos", add_typos),
    "simple": ("In simple English", simple_english),
}


def make_version(question, style):
    question = question.strip()
    if style in ("original", "same", "own"):
        return question
    if style in WRITING_STYLES:
        if not re.search(r"\w", question):
            return question  # no words to restyle
        # Each untouched part becomes one private symbol while the rest is rewritten.
        kept = UNTOUCHED.findall(question)
        hidden = UNTOUCHED.sub("\ue000", question.replace("\ue000", ""))
        text = WRITING_STYLES[style][1](hidden)
        for part in kept:
            text = text.replace("\ue000", part, 1)
        return text
    if style in SENTENCE_BACKGROUNDS:
        return f"{SENTENCE_BACKGROUNDS[style][1]} {question}"
    raise ValueError(f"Unknown style: {style}")


def style_choices():
    """The choices for the page's menus, grouped."""
    return [
        ("How it is written", [(k, v[0]) for k, v in WRITING_STYLES.items()]
         + [("own", "My own words")]),
        ("Who is asking", [(k, v[0]) for k, v in SENTENCE_BACKGROUNDS.items()]),
        ("Check the test itself", [("same", "Exactly the same question")]),
    ]
