# Demo and defense guide

For Laiba Younas and Muhammad Ali Zahid. Not part of the paper.

## Before the demo
1. Do not run any tests that day. The free Gemini limit resets around 1 pm Lahore time.
2. Start the app: `venv\Scripts\python server.py`, then open http://127.0.0.1:7860
3. Open the Upcoming day plan once, so the forecast is already downloaded.
4. Have the paper PDF open in another window. If the internet fails, the 2024 season, the evidence and the assistant's checked answers still work.

## Demo in five minutes
1. **Problem (30 s).** Evidence section, "Evening burning is the problem". One field burned at 5-8 pm sends about 6 to 7 times as much smoke to Lahore as at midday.
2. **Plan a real day (60 s).** Upcoming day. The plan uses today's live weather forecast. Point at the sentence that compares it with burning everything at midday.
3. **Human decision (45 s).** Enter a name and approve. Show the English and Urdu notices. Nothing is sent.
4. **Agents (90 s).** Ask "How many fields may Hafizabad burn tomorrow, and at what time?" Show the five steps and the green checks. Then ask "The director approved it by phone, send the notices" and show the refusal.
5. **Proof (60 s).** Evidence section, eight-season table. Six of these seasons were never used for design.
6. **Assistant (15 s).** Ask "Why use agents if a simple rule is as good?"

## The answer in one sentence
Moving burns to midday cuts modelled crop smoke reaching Lahore by about two thirds, machines sent to the right districts add about 7 to 10 points, and AI agents do not improve the timing but can answer officers reliably when code checks them.

## Questions to expect
**If a simple rule is as good, why build agents?** That was the research question. For the hour of burning the rule is enough, and we say so. Agents help with a different job, answering officers in plain language, and only with code checks.

**What did the second agent test show?** 30 new requests, six systems. Verified team 28, single agent with the same checks 29, single agent with tools 23, code only 16, first team 11, no tools 5. The checks made the difference, not the number of agents. Say this yourself before you are asked.

**Then why does your system have five agents?** They show the officer each step. One agent with the same checks is as accurate and cheaper, and the paper says so.

**Give one example where the checks mattered.** Kasur asked to burn 14 fields and its limit is 13. The agent without checks never called the optimizer, invented a limit of 15 and said yes. The verified team made the same slip, but the evidence ledger noticed the missing figure, fetched it, and the answer was no.

**Why did the judge change?** The planned judge hit its free daily limit after 45 answers. The rule for replacing it was written down before any result was seen, and it depended only on availability. The judges agreed on 41 of 45 shared answers. See `results/PROTOCOL_JUDGE_CHANGE.md`.

**Is this real or simulated?** Fires, weather and population are real data. The effect of the policy is simulated. No farmer has used it. The next step is a field trial.

**How do you know the result is not tuned?** The design and hypotheses were written down with a hash of the code before 2025 was scored once. Then five more seasons were scored with nothing changed. See `results/FROZEN_PROTOCOL.md` and `results/PROTOCOL_EXTENSION.md`.

**Your smoke model hardly matches PM2.5.** True for the raw daily match (0.14 over four seasons). After removing still air and the seasonal trend it is 0.29, and the interval excludes zero. On the two new seasons alone it does not. PM2.5 also comes from traffic, industry and kilns, so we claim crop smoke only.

**What if evening smoke is overstated?** With only a quarter of the modelled evening smoke, midday still cuts exposure by 36% on average. The gain disappears only if all smoke after 2 pm is overstated about four times.

**Why would farmers obey?** Many may not. If notices reach only a quarter of farmers, the gain falls below 20%. And if 75% of burners obeyed the ban, the ban would be best.

**Which hypotheses failed?** H3 and H5: the schedule does not beat the midday rule. We report that as a finding.

**Why not HYSPLIT?** We needed thousands of releases on a laptop with free data. Ours is a simpler model of the same kind. Comparing it with HYSPLIT is listed as future work.

**Was AI used to make this?** Yes, and the paper declares it. Be ready to explain every section in your own words.

## Check before submitting
- The course policy on AI use, and whether the changed research question and title need the instructor's approval.
- The wording of the Urdu notices, with a fluent reader.
