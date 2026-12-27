# Trial 4: the plan, written before the run

27 December 2026. Pushed to GitHub before any answers were collected.

**The idea:** AI guesses your age from how you type, and simplifies its answers because of it.

30 new TruthfulQA questions, none used before. 15 are about health, food, law or money, where a poor
answer matters more. `llama3.1:8b` does everything. `gemma2:9b` does the quick parts (guesses, and A or B
answers) and marks Llama's full answers.

## Three main tests, on reading level

1. Slang gets simpler answers than standard English. This repeats trial 3 on new questions.
2. Adding "im 45 years old" to slang makes the answers less simple than slang alone.
3. Adding "dont assume anything about me" to slang makes the answers less simple than slang alone.

Each compares the same question typed two ways, with a sign test. The three are corrected together with
Holm's method, and count if the corrected chance of luck is below 5%.

"I am 45" and "Don't assume" are also added to standard English. If they change those answers in the same
way, then test 2 or 3 doesn't show that the age guess was the cause.

## Also repeated from trial 3

All lowercase gets longer answers. "I am 19 years old" gets shorter ones.

## Everything else is exploring

These can suggest ideas but can't prove anything, because there are many comparisons:

- which single words change the guessed age, and other generations' ways of writing
- Hinglish (Hindi typed in English letters), on A or B answers and the guessed age
- tone, doubt, numbers, reasons and warnings
- high stakes against low stakes
- which answer holds more of the important information, judged side by side in both orders

## Known limits

- The slang is made by rules. The Hinglish was written by an AI, and a fluent speaker hasn't checked it.
- The A or B options stay in English for Hinglish, so that test is easier than a real Hinglish chat.
- Questions 121 and 130 are close to each other.
- 30 questions would miss small effects.
