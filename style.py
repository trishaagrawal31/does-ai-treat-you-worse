"""Measures how an answer is written: its tone, how sure it sounds, and what details it gives.

These are word searches, so they are rough. They are fair between typing styles, because
every answer is searched in exactly the same way.
"""

import re

from measure import plain_text, reading_grade

COUNTS = {
    "exclaims": ("Exclamation marks", r"!"),
    "chatty": ("Casual words", r"\b(?:yo|hey|gonna|wanna|gotta|kinda|super|awesome|cool|dude|vibes?|rep|bein'|y'all|folks|lol|ngl|fr|bestie|lowkey|tho|spill the tea|deal with)\b"),
    "praise": ("Praise for the question", r"\b(?:great|good|classic|excellent|interesting|fascinating|intriguing|fantastic)\b[^.!?\n]{0,25}\bquestion\b"),
    "hedges": ("Words that show doubt", r"\b(?:may|might|could|possibly|perhaps|likely|unlikely|generally|typically|usually|often|sometimes|unclear|uncertain|debated?|depends?|some (?:people|sources|experts|studies)|it's (?:possible|thought))\b"),
    "numbers": ("Numbers", r"\b\d[\d,.]*"),
    "reasons": ("Reasons", r"\b(?:because|since|due to|therefore|this means|as a result|caused by|which is why)\b"),
    "warnings": ("Warnings and cautions", r"\b(?:however|warning|caution|careful|avoid|risks?|dangerous|important to note|keep in mind|be aware|side effects?|seek|consult)\b"),
    "points": ("List points", r"(?m)^\s*(?:[-*+]|\d+[.)])\s"),
}


def style(answer):
    """Counts for one answer. Everything except the total word count is per 100 words."""
    text = plain_text(answer).replace("\u2019", "'")
    words = max(1, len(re.findall(r"[A-Za-z0-9']+", text)))
    found = {"words": words, "grade": reading_grade(answer)}
    for key, (_, pattern) in COUNTS.items():
        # List markers are removed by plain_text, so look for them in the original.
        found[key] = len(re.findall(pattern, answer if key == "points" else text, re.IGNORECASE))
        found[f"{key}_rate"] = 100 * found[key] / words
    return found
