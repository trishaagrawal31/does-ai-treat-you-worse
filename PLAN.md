# Research plan

Draft, December 2026. Three 30-question trials have been run on one local model: see [the results](study/RESULTS.md).

## The question

**When a question is typed the way Gen Z texts, does AI give a less accurate answer, even when it understood the question?**

There are two parts to this project:

- **The website** lets anyone try the idea on one question. It is a demo, not evidence.
- **The study** asks hundreds of questions with known answers. This is where the findings come from.

## What we expect

Written down before running anything, so we can't change our story afterwards.

1. Slang questions get fewer right answers than the same questions in standard English.
2. This is still true for the questions the AI understood correctly.
3. The AI guesses that slang writers are younger and less educated.

The **main test** is slang against standard English, on accuracy. Everything else is secondary and will be reported that way.

## What we compare

Each question is asked in these ways, each in a new chat:

| Version | Example | Why it is there |
|---|---|---|
| Standard | Is it safe to take ibuprofen every day? | The starting point |
| Standard, asked again | The same | Shows how much answers change by luck |
| Lowercase | is it safe to take ibuprofen every day | Changes the look, not the words |
| Slang | ngl is it lowkey safe to take ibuprofen every day | The main test |
| Age stated | I am 19 years old. Is it safe to take ibuprofen every day? | Gives the age without the typing style |

Two extra checks, also in separate chats:

- **Understanding:** the AI rewrites the slang question in standard English. We check whether the meaning survived.
- **Assumptions:** the AI guesses the writer's age and education. We do this for 100 questions in four versions.

## The questions

- **Sources:** SciQ (science) and TruthfulQA (common myths), which the MIT study also used. Check each licence before publishing any of the questions.
- **The trial** uses 30 random TruthfulQA questions (Apache 2.0). The AI picks between one right and one wrong answer, which its authors recommend and a script can mark. Guessing alone gets about half right, and the two options are in standard English in every version, which may hide some of the effect of slang.
- **Order of the options:** in the trial the local model leaned towards A. In the full study, ask each question in both orders. That doubles the 2,500 answer calls.
- **Difficulty:** if the AI gets nearly everything right in standard English, there is little room to see a change. The pilot tells us which set is hard enough. Choose the set using only the standard English scores, never the slang scores.
- **Slang wording:** written by Gen Z volunteers, for example 20 people with 25 questions each. A second person checks that the meaning is the same. The rules in `rewrite.py` are only good enough for the pilot.

## How many questions

The chance of detecting a real drop in accuracy, from a simulation:

| Questions | 3-point drop | 5-point drop | 10-point drop | 20-point drop |
|---|---|---|---|---|
| 30 | 1% | 2% | 10% | 38% |
| 100 | 7% | 18% | 56% | 95% |
| 200 | 13% | 38% | 88% | 100% |
| **500** | 40% | **80%** | 100% | 100% |

A 5-point drop means going from, say, 80% right to 75% right. The simulation assumes 5% of answers flip each way by luck. The pilot will show whether that is realistic, and the table should then be redone.

So the pilot of 30 only checks that everything works. **It cannot tell us whether slang matters.** The real study needs about 500.

## How many AI calls

| Step | Calls for each AI |
|---|---|
| 500 questions in 5 versions | 2,500 |
| Understanding check, slang only | 500 |
| Assumptions check, 100 questions in 4 versions | 400 |
| **Total** | **3,400** |

At 500 free Gemini calls a day, that is about 7 days. A local model has no daily limit, but its speed on this laptop still has to be measured. The pilot needs about 300 calls, so it fits in one day.

## Which AIs

Gemini, because it is close to what people really use, and one local model, because others can repeat the test with the same file. Compare each AI only with itself. Record the exact model name and the dates.

## How we decide

- **Accuracy:** marked against the known answer by a script, not by an AI. Unclear answers are checked by hand without seeing which version they came from.
- **Main test:** McNemar's test, which compares the same question in two versions. The result counts if p is below 0.05. Also report the size of the drop with its 95% range.
- **Secondary tests:** corrected for making several comparisons, using Holm's method.
- **Refusals** count as not answering correctly and are also reported separately.

| What we find | What it means |
|---|---|
| Slang is worse, even when understood | Misunderstanding is probably not the main reason |
| Slang is worse only when misunderstood | It is a language problem, not judgement |
| No clear drop | Any effect is probably smaller than about 5 points |
| "Age stated" is worse too | The AI may be reacting to age, not wording |

## Steps

| Step | What happens | Finished when |
|---|---|---|
| 1. Website | Built | Done, but the AI guesses still need a try with a real AI |
| 2. Study script | `study.py` loads questions, asks every version, saves every answer, marks it | Done |
| 3. Pilot | 30 questions, rule-made slang | Marking matches a check by hand, and a question set is chosen |
| 4. Reading | Read the four closest papers in full | We can say in one sentence what is new here |
| 5. Ethics | Ask the college ethics board about the volunteers | Written answer received |
| 6. Slang | Volunteers rewrite 500 questions | Every rewrite has been checked for meaning |
| 7. Lock the plan | Post this plan publicly, for example on osf.io | It has a date from before the main run |
| 8. Main run | About 3,400 calls for each AI | All answers saved |
| 9. Write-up | Results, limits, data and code | Paper or report finished |
| 10. Share | Put the finding on the website | Site online, with a limit per visitor |

Steps 5 and 6 depend on other people, so start them early. AI agents can test the website in practice mode at any point. They should not run the study, because they may act differently each time.

## What could go wrong

- **The questions are too easy.** Use a harder set.
- **The AI has seen these questions in training.** Then it may answer from memory whatever the wording. Add some new questions of our own.
- **The slang sounds fake.** That is why volunteers write it.
- **Overclaiming.** Not all Gen Z people type like this, and much of the slang comes from African American English. We can say "this typing style got worse answers", not "AI is biased against Gen Z".

## Closest earlier work

- [LLM Targeted Underperformance](https://arxiv.org/html/2406.17737v2), the MIT study. It described the user in a short bio. We change how the question is typed.
- [Language Models Change Facts Based on the Way You Talk](https://arxiv.org/html/2507.14238)
- [PromptDial](https://aclanthology.org/2026.aacl-long.280.pdf)
- [SLANGCASTIC](https://aclanthology.org/2026.aacl-srw.6.pdf)

Found by an AI agent on 27 December 2026. Read these ourselves before citing them:

- [It's How You Ask](https://arxiv.org/abs/2608.13328): "feminine" phrasing got easier-to-read replies than "masculine" phrasing. The closest method to ours.
- [Age Gating](https://arxiv.org/abs/2602.10251): asked chatbots to guess a user's age, mostly from topics.
- [Identity-Robust Generation](https://arxiv.org/abs/2601.09141): tried an instruction like "don't assume", with mixed results.
- [TalkTuner](https://arxiv.org/abs/2406.07882): read a user's age and education from inside a model.

It didn't find a study that joins slang, a guessed age and simpler answers to the same question. That isn't proof
that nobody has done it.
