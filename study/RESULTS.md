# Trial results

Both trials: 27 December 2026, `llama3.1:8b` (4.9 GB version) in Ollama 0.40.26 on a MacBook Air M5
with 16 GB. The same 30 questions each time, so the second trial is not independent evidence.

**In short:** slang didn't change how many answers were right in a way we could detect. It did change
who the AI thinks is writing: someone younger and less educated.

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
