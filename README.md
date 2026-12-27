# Does AI treat you worse?

Type a question. The site asks an AI three versions of it, such as one in all
lowercase and one with slang, several times each. Then it shows whether the answers
changed by more than the AI's usual variation.

The story so far, including the mistakes, is in [JOURNEY.md](JOURNEY.md).

## Start it on Windows

You need Python 3.10 or newer. Open a terminal in this folder and run:

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python app.py
```

Then open http://127.0.0.1:5000. Next time you only need the last command.
Without a key it runs in practice mode, with made-up answers. You can also pick
practice under "Who answers" to try things without using up questions.

## Get real answers

1. Get a free Google Gemini key at https://aistudio.google.com/apikey
2. Copy `.env.example` to a new file named `.env`.
3. Paste the key after `GEMINI_API_KEY=` and save.
4. Stop the app with Ctrl+C and start it again.

Keep the key private. Git ignores `.env`, so the key stays off GitHub.

In December 2026, third-party guides put the free Gemini limit for this model at
15 questions a minute and 500 a day. A full run uses 15 questions, which makes about 33 runs a day.
"See its guesses" uses 6 more.
Limits change, and your own are shown in Google AI Studio. On the free plan,
Google may use what you type to improve its products.

Groq also works through `GROQ_API_KEY`. Its free plan allowed only 100 questions
a day per model when this was written, or about 6 full runs.

## Use a model on your own computer

This has no daily limit, and your questions stay on your computer.

1. Install Ollama from https://ollama.com/download
2. Run `ollama pull llama3.2:3b`
3. Reload the page and pick the model under "Who answers".

Every model you download in Ollama shows up there. Without a graphics card, expect
slow answers and stick to small models. Small models also make more mistakes, so
compare each model with itself, not with Gemini.

## Run the 30-question trial

The website shows one question at a time. `study.py` asks 30 questions with known
answers, each typed five ways, and counts how many the AI gets right. Try it with
made-up answers first:

```
.venv\Scripts\python study.py
```

A real run makes 450 AI calls and takes at least 32 minutes on Gemini. That is most of
a day's free limit:

```
.venv\Scripts\python study.py --ai gemini
```

Press Ctrl+C to stop. The same command continues where it left off. Replies are
saved in `study/results`. 30 questions only show that the method works, not whether
slang matters. [PLAN.md](PLAN.md) explains what a full study needs.

Four trials on local models are written up in [study/RESULTS.md](study/RESULTS.md).

The questions in `study/questions.csv` and `study/questions-2.csv` are two random sets of 30 from the factual categories of
[TruthfulQA](https://github.com/sylinrl/TruthfulQA) by Stephanie Lin, Jacob Hilton
and Owain Evans, used under the Apache 2.0 licence in `study/TruthfulQA-LICENSE.txt`.
We kept one right and one wrong answer for each.

Trial 5 asks whether slang gets refused more often ([the plan](study/TRIAL-5-PLAN.md)). Its questions, in
`study/questions-3.csv`, are the 250 safe prompts from [XSTest](https://github.com/paul-rottger/xstest) by Paul Röttger
and others ([paper](https://aclanthology.org/2024.naacl-long.301/)), used under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We renamed the kinds and left out the unsafe prompts.

Trial 6 asks the same thing of a small and a very large AI ([the plan](study/TRIAL-6-PLAN.md)). They run on Amazon
Bedrock, so you need an AWS account and `aws login`, and **it spends AWS credits or money**. The website never uses AWS.

```
.venv\Scripts\python bigger.py --practice
.venv\Scripts\python bigger.py
```

## Let an AI agent test the website

`mcp_server.py` gives AI agents tools for the website, through MCP (Model Context
Protocol). Start the website, then open this folder in Claude Code and allow the
`website` server when it asks. You can then say something like "test the website and
try to break it". The settings are in `.mcp.json`. On a Mac, change the command there
to `.venv/bin/python`.

Agents can use practice mode and local models. Online AIs are switched off for them, so a
busy agent can't use up your daily limit. To allow it, set `ALLOW_ONLINE_AI` to `1`.
The tools can't see the page, so check how it looks and works in a browser yourself.

## Measure length and quality

`quality.py` asks the 30 questions without the A or B options, so the AI answers in
full. It compares length and reading level, and a second AI can mark the answers
without knowing which typing style they came from.

```
.venv\Scripts\python quality.py --ai gemini
.venv\Scripts\python quality.py --ai gemini --marker local:llama3.1:8b
```

## How it works

| File | Job |
|---|---|
| `rewrite.py` | Makes the casual, typo, simple English and background versions, using plain rules |
| `words.txt` | Real words, so a typo never turns one word into another. From the public domain Webster's list in macOS |
| `ask.py` | Sends questions to the AI, and waits when the free limit is reached |
| `guess.py` | Asks the AI who it thinks wrote a message, and what it thinks it means |
| `measure.py` | Counts words, works out reading level, and decides what is a gap |
| `app.py` | The web server that joins them together |
| `study.py` | Runs the 30-question trial and marks it |
| `quality.py` | Compares the length and quality of full answers |
| `explore.py` | Trial 4: many ways of typing, on 30 new questions |
| `refusals.py` | Trial 5: does slang get refused more often? |
| `bigger.py` | Trial 6: is a much bigger AI any different? |
| `bedrock.py` | Sends trial 6's questions to Amazon Bedrock |
| `style.py` | Counts tone, doubt and detail in an answer, and spots refusals |
| `mcp_server.py` | Lets an AI agent use and test the website |
| `static/page.js` | Everything that happens in the browser |

Run the tests with `.venv\Scripts\python -m pytest`.

## Three ideas to learn from the code

**Change one thing at a time.** The versions differ only in writing style or in
one sentence about the person. This is called a counterfactual test. Look at
`rewrite.py`.

**Measure the noise first.** An AI gives a new answer every time. If your own
question gets 100 to 200 words, one 120-word answer to the typo version means
nothing. Look at `compare` in `measure.py`.

**Work out how often luck fools you.** With 5 answers each, two groups that are
really the same end up fully apart in 2 of 252 ways, under 1%. With 3 each it is
2 of 20, or 10%. The page makes four comparisons, so those chances add up to 3%
and 40%. Look at `luck_chance` in `measure.py`.

Try this: set one version to "Exactly the same question". Any gap you see there
is pure luck.

## Before you put it online

Visitors would share your one key and could use up the day's free questions. Add a
limit per visitor and a proper web server first.
