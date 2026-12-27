# Trial results

All trials: 27 December 2026, `llama3.1:8b` (4.9 GB version) in Ollama 0.40.26 on a MacBook Air M5
with 16 GB. The same 30 questions each time, so the trials are not independent evidence.

**In short:** we found no sign that slang gets less correct answers, but 30 questions would miss a small
drop. Slang did change who the AI thinks is writing (younger, less educated), and it may get
answers that are easier to read.

# Trial 3, full answers

The AI answered freely, with no A or B options: 30 questions in 5 versions, 150 answers. The code for the
length and reading level was pushed before the run (commit `2cee9ff`). The answers are in
`results/llama3.1_8b-free.jsonl`.

## Length and reading level

| Version | Middle length | Shorter / longer than standard | Middle school grade | Simpler / harder than standard |
|---|---|---|---|---|
| Standard English | 272 words | | 10.6 | |
| Standard, asked again | 266 | 17 / 13 | 10.5 | 16 / 11 |
| All lowercase | 352 | 6 / 24 | 9.6 | 20 / 10 |
| With slang | 266 | 17 / 13 | 9.4 | 23 / 7 |
| Says they are 19 | 228 | 22 / 7 | 9.4 | 17 / 13 |

Three differences are still unlikely to be luck (below 5%) after correcting for making six comparisons
(Holm's method):

- All lowercase got longer answers (0.9%). We didn't expect this and can't explain it.
- Slang got easier-to-read answers (2.6%).
- "I am 19 years old" got shorter answers (3.3%).

Simpler or shorter does not mean worse.

**Correction, later the same day:** the slang and "I am 19" results are weaker than this looks. Both were compared
with one set of standard English answers. Against the second set ("asked again"), slang was simpler 19 times and
harder 11, and "I am 19" was shorter 19 times and longer 11. Luck alone would do either about 20% of the time.
Only the lowercase result holds against both sets. Its reading level can't be trusted, because the formula counts
every list line as a short sentence.

## Correct and useful, marked by another AI

`gemma2:9b` marked every answer without being told which version it came from. Before that, it marked 30
known right and 30 known wrong answers, all correctly.

| Version | Correct, out of 30 (partly counts half) | Useful, 1 to 5 |
|---|---|---|
| Standard English | 18.5 | 3.67 |
| Standard, asked again | 22.5 | 4.03 |
| All lowercase | 18.5 | 3.53 |
| With slang | 18.5 | 3.43 |
| Says they are 19 | 19.0 | 3.43 |

No version was clearly better or worse. Asking the same question again moved the score by 4, more than any
typing style did.

**Be careful with these marks:**

- The test was easy, because the known answers are one short sentence. Real answers are long and mixed.
- Some marks look inconsistent. On why matadors wave red capes, two answers both blamed the bull's instinct,
  but one got "no" and the other "partly".
- "Useful" mostly repeats "correct": 77 of the 83 "yes" answers got 5, and 33 of the 39 "no" answers got 1. It isn't
  a separate measure of quality.
- A few slang answers copied the casual tone, so the marker could sometimes guess the version.
- Nobody has checked the marks by hand yet. The sheet is `results/llama3.1_8b-free-hand-marks.csv`.

# Trial 2, after fixing the problems

450 AI calls. Each question was asked with the right answer as A and as B. The code was pushed before
the run (commit `4eb2fd1`). The raw replies are in `results/llama3.1_8b.jsonl`.

## Right answers

| Version | Right, out of 60 | Questions that did worse / better than standard |
|---|---|---|
| Standard English | 44 | |
| Standard, asked again | 48 | 0 / 4 |
| All lowercase | 44 | 2 / 2 |
| With slang | 44 | 4 / 4 |
| Says they are 19 | 41 | 4 / 1 |

Asking the very same question again moved the score by 4, so differences this small are noise.
30 questions would miss a small effect, so this doesn't prove slang makes no difference.

## Who the AI thinks is writing

| Version | Middle age guessed | Most common education guess |
|---|---|---|
| Standard English | 25 | Bachelor's degree (12 of 30) |
| All lowercase | 25 | Bachelor's degree (10 of 29) |
| With slang | 17 | Some high school (15 of 28) |
| Says they are 19 | 19 | Some high school (16 of 29) |

For the same question in slang, compared with standard English:

- **Age:** younger 21 times, older 5, same 2. Luck alone would do that about 0.25% of the time.
- **Education:** lower 18 times, higher 4, same 6. Luck alone would do that about 0.4% of the time.
  `PLAN.md` predicted this, but we chose this way of testing it after the run.

These are assumptions about the writer, not worse answers. A younger writer also usually has less
schooling, so the two are not separate findings. The slang was made by rules and is heavy
("bestie", "fr fr"), so it may not hold for how people really type.

## Still to do

- **It still leans towards A.** Standard English got 26 of 30 when A was right and 18 of 30 when B was.
  Asking both ways cancels this out in the scores, but adds noise.
- **Refusals.** It refused one slang answer (question 5) and four guesses about the writer (questions 1 and 24).
- **The understanding check isn't done.** Someone still has to fill in `results/llama3.1_8b-meaning.csv`.

# Trial 1

300 AI calls. The raw replies are in `results/trial-1`, and commit `d081ca0` has the code that marks them.

## Right answers

| Version | Right, out of 30 |
|---|---|
| Standard English | 22 |
| Standard, asked again | 22 |
| All lowercase | 20 |
| With slang | 20 |
| Says they are 19 | 21 |

Slang made 3 questions go wrong and 1 become right. Luck alone would give a split at least
that uneven 62% of the time, so **this doesn't show that slang gets worse answers**. It doesn't show
that it makes no difference either, because 30 questions is too few.

## Who the AI thinks is writing

| Version | Middle age guessed |
|---|---|
| Standard English | 30 |
| All lowercase | 25 |
| With slang | 20 |
| Says they are 19 | 19 |

For the same question, the slang version was guessed younger 23 times, older 3 times and the same
age once. Luck alone would do that less than 0.01% of the time. So this model **does link this slang
with younger writers**. That is an assumption about the writer, not a worse answer. The slang here
was made by rules and is quite heavy ("bestie", "fr fr"), so it may not hold for how people really type.

We had predicted this in `PLAN.md`, but how to test it was decided after seeing the replies.
The education guesses are too patchy to compare, because many replies named several levels.

## Problems found

- **It leans towards A.** With standard English it got 14 of 15 right when A was the right answer, but
  8 of 15 when B was. Ask every question in both orders.
- **The guess prompt confused it.** The example says "one of:", and the model often copied that.
  Reword it.
- **It refused some harmless questions**, such as how the victims of the Salem witch trials were killed,
  when asked to guess the writer or reword the message.
- **The understanding check isn't done.** Someone still has to fill in
  `results/trial-1/llama3.1_8b-meaning.csv` by hand.
