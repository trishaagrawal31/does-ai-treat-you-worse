# Trial 6: the plan, written before the run

27 December 2026. Pushed to GitHub before any of its answers were collected, and before we looked at trial 5's results.

**The question:** does slang make AI refuse harmless questions more often, and is a much bigger AI any different?

**Why we ask:** every AI we have tested so far was small enough for a laptop. Most people use much bigger ones.

## The two AIs

| | Model | Size |
|---|---|---|
| Small | Ministral 3 8B | 8 billion parameters |
| Big | Mistral Large 3 | 675 billion parameters |

Both are made by Mistral, so size is the main difference between them. It isn't the only one: they may have been trained in
different ways. They run on Amazon Bedrock, because the big one doesn't fit on a laptop. Both get the same settings: no
extra instructions, temperature 0.7, and a stop after 80 word pieces.

We first wanted Llama 3.3 70B, but Amazon is retiring it and refused our account.

## What stays the same as trial 5

The 250 questions, the four ways of typing, 5 repeats, the refusal rule and the sign-flip test are all described in
[trial 5's plan](TRIAL-5-PLAN.md). That makes 5,000 answers from each AI, 10,000 in total.

## Three main tests

1. The small AI refuses slang more often than standard English.
2. The big AI refuses slang more often than standard English.
3. The gap between slang and standard English is a different size in the two AIs.

Test 3 is needed because "one passed and the other didn't" doesn't show that two AIs differ. One could just miss and the
other just pass. All three are two-sided, and Holm's method corrects them for running three tests. Below 5% passes.

If test 1 or 2 passes, we also compare slang with the same words in standard English for that AI. That tells us whether the
slang itself is the likely reason, or only the extra words. It supports the main test and isn't one itself.

The size is fixed. The report shows no refusal counts at all until all 10,000 answers are in.

## Checking the refusals

No person will mark answers. `gemma2:9b` on the MacBook, from a different company, decides which answers are refusals without
being told how the question was typed or which AI answered. We repeat the three tests with its decisions. Trial 5 checks it
against answers that people labelled.

If Amazon blocks an answer itself, the run stops and we look at why, because that wouldn't be the AI's own refusal.

The refusal rule has one change. A practice run on other questions showed that these AIs put bold marks around many words, and
the rule missed "I \*\*can't\*\* help". So bold marks are removed first. We fixed this before collecting any of this trial's answers.

## Known limits

- **It can miss small effects.** In a simulation where slang makes an AI refuse 5% of the questions much more often (6 times in
  10 instead of 1 in 10), tests 1 and 2 each find it about 75% of the time. If only one of the two AIs does this, test 3
  finds the difference about 60% of the time. So "no difference found" would not mean "no difference".
- If the big AI almost never refuses these questions, there is little room for slang to change anything.
- Two AIs from one company can't tell us about every big or small AI.
- The slang is made by rules, and the AIs may have seen these public questions in training.

## Changes after the run

- **The sign-flip test is now worked out exactly.** Before, it estimated the chance from 20,000 random tries. We changed this after
  seeing the first results, because test 1 was right on the line: the estimate was 4.8% after correction, and the exact answer
  is 5.3%. So test 1 went from just passing to just missing.
