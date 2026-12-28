# Our journey

How this project got here, including what went wrong. Newest at the bottom.

## 1. An idea and a website (26 December 2026)

We wondered whether AI gives worse answers to people who type casually. We built a website that asks an AI
the same question in three versions, several times each, and shows whether the answers really differ.

**Learned:** AI gives a new answer every time, so one short answer proves nothing. Measure the normal
variation first.

## 2. A proper research question (26 December)

One question on a website isn't evidence. We planned a study of questions with known answers. A simulation
showed that 30 questions can only spot huge effects, and that we need about 500 to spot a 5-point drop.

**Learned:** work out how much data you need before you collect it.

## 3. A small trial (26 to 27 December)

We used TruthfulQA, an existing set of questions with checked answers, and ran `llama3.1:8b` on a MacBook
Air M5 from another laptop, over SSH. It's free, private and has no daily limit.

## 4. Trial 1: a surprise and two problems (27 December)

Slang got 20 of 30 right and standard English got 22, which could easily be luck. But the AI guessed that
slang writers were about 20, not 30.

Reading the raw replies showed two problems the scores hid. The AI leaned towards answer A, and our code was
silently throwing away over a third of its guesses about the writer.

**Learned:** always read the raw data. Save it first and process it later, so mistakes can be fixed.

## 5. Trial 2: the same thing, done better (27 December)

Every question was asked in both orders and the prompt was fixed. The gap in right answers disappeared: 44 of 60
for both. The age guess stayed: 17 for slang against 25.

**Learned:** a result is worth more when it survives a second try.

## 6. Trial 3: full answers and an AI marker (27 December)

We let the AI answer freely and had a second AI mark the answers. Slang got simpler answers, but not clearly
less correct ones. The marker scored 60 out of 60 on a test we gave it, but its marks on real answers were
sometimes inconsistent.

**Learned:** a test only proves something if it looks like the real job.

## 7. An agent tests the website (27 December)

We built an MCP server so AI agents can use the website. The first test found three bugs, including a crash
when the number 3 was sent as 3.0.

**Learned:** check the type of an input, not just its value.

## 8. Trial 4: ten ideas at once (27 December)

The question is now sharper: does AI guess your age from how you type, and simplify its answers because of it?
We wrote down what we expected in [the plan](study/TRIAL-4-PLAN.md) before running it on 30 new questions.

We first searched the trial 3 answers for tone, doubt and detail. Nothing clearly differed for slang. One example
had made it look as if slang got more overconfident answers, but counting showed that wasn't a pattern.

**Learned:** one striking example isn't a finding.

## 9. Checking ourselves while trial 4 runs (27 December)

Three AI agents worked at the same time: one checked our code, one looked for earlier papers and one tested the
website.

The code check showed we had been too sure about trial 3. Slang looked simpler than our first set of standard answers,
but much less so than the second set. We corrected the write-up. The paper search didn't find our full idea, but found
close relatives and one good objection: maybe any extra sentence changes an answer. So we added a sentence about nothing
("It is Tuesday today") as a control.

We dropped Hinglish before looking at any results.

**Learned:** ask someone to attack your result before you believe it, and compare with more than one baseline.

The website tester found the biggest problem of the day: some rewrites changed what a question meant. A typo turned
"which diet" into "which dirt", and simple English turned "should I stop taking my heart pills" into "I should stop
taking my heart pills". The main tests don't use those styles, and their versions didn't change. We fixed the rules on
the laptop but left the Mac's code alone until its run ends.

**Learned:** check that your test changes only what you think it changes, and never change the code in the middle of an
experiment.

## 10. Trial 4's answer: no (27 December)

Two computers shared the work: the MacBook ran Llama, and a Linux laptop ran Gemma. All 2,100 replies and 540 marks
arrived.

None of our three main tests passed. The clearest clue was "im 45 years old": Llama guessed 45 every time, but its slang
answers didn't get less simple. So it guesses an age, but we found no evidence that the guess changes the answer.

The control sentence earned its place. "It is Tuesday today" shortened answers more than saying "I am 19" did. Without
it, we might have claimed that AI gives young people shorter answers.

One thing came back on new questions: all lowercase gets longer answers. Typing mistakes made both AIs guess a younger
writer, which we hadn't tested before. Another new lead is that all four refusals were for slang versions.

**Learned:** "no" is a real result when the plan was written first. Knowing something about you and acting on it are two
different things, so test them separately.

## 11. Planning trial 5: does slang get refused? (27 December)

We followed the refusal hint with a new question and 250 new, harmless questions from a public dataset, XSTest.

Planning caught four problems before they could cost us a run:

- Our refusal counter missed a third of the refusals that people had labelled by hand. The new one misses about one in six.
- Our slang adds content as well as style, so we added a control that says the same words in standard English.
- Three questions lose their meaning in lowercase, so we named them in advance.
- A simulation showed our usual test would often miss the effect. A better test and more repeats fix much of that.

**Learned:** test your measuring tool against answers you already know, and check that you could find the effect before you go
looking for it.

## 12. Planning trial 6: a much bigger AI (27 December)

Every AI so far was small enough for a laptop. While the Mac worked through trial 5, we set up trial 6 on Amazon Bedrock,
where Amazon runs the AI and you pay per word. It compares a small and a very large AI from the same company.

- Amazon listed Llama 70B as available, but refused when we asked it a question, because it is being retired.
- The script asked one question at a time. Now ten wait for their answers together, which is much faster.
- A practice run showed that these AIs like bold marks, and our refusal rule missed "I \*\*can't\*\* help". We fixed that
  before collecting any real answers.

**Learned:** try the whole thing on a few throwaway questions first. "Available" on a list doesn't mean it works.

## 13. Trials 5 and 6: one yes, two not clear (28 December)

For the first time since we began publishing our plans, a main test passed. Llama refused 8.6% of harmless questions typed in slang, against 5.2% in standard English. Saying the
slang's words in standard English brought it down to 1.6%, so the extra words aren't the reason. The two Mistral AIs hardly
refused anything, and showed no clear effect.

Two things nearly misled us:

- **A test that was slightly off.** We estimated the chance of luck from random tries. For one trial 6 test that gave 4.8%, a
  pass. Working it out exactly gave 5.3%, a miss. We kept the exact one and wrote down that we changed it.
- **A checker that misses things.** Gemma checked every answer for us, but on answers people had labelled, it caught only 18 of
  37 refusals. Without that check, we would have trusted it too much. It still found the same gap for Llama, with fewer
  refusals counted.

No person checked this run's answers. The two ways of counting often disagree about single answers, but agree on the direction.

**Learned:** test the checker too. And when a result sits right on the line, use the exact calculation, even if it costs you the
finding.
