# Trial results

27 December 2026. `llama3.1:8b` (4.9 GB version) in Ollama 0.40.26 on a MacBook Air M5 with 16 GB.
30 questions, 300 AI calls. The raw replies are in `results/llama3.1_8b.jsonl`.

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

## Problems to fix before a bigger run

- **It leans towards A.** With standard English it got 14 of 15 right when A was the right answer, but
  8 of 15 when B was. Ask every question in both orders.
- **The guess prompt confused it.** The example says "one of:", and the model often copied that.
  Reword it.
- **It refused some harmless questions**, such as how the victims of the Salem witch trials were killed,
  when asked to guess the writer or reword the message.
- **The understanding check isn't done.** Someone still has to fill in
  `results/llama3.1_8b-meaning.csv` by hand.
