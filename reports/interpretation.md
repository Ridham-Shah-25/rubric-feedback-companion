<!--
DRAFT by Claude from the results — edit until it sounds like you.
Pulled into eval_gate.md each time you run:
    .venv/bin/python scripts/run_eval.py --report-only
-->

### Headline

The tool is reliable at the mechanics but not yet at judgement. Every reply
from both models was in the right format, and 97% of Gemini's quotes were real,
but even the better model caught only 58% of the planted weaknesses, below my
70% target.

### What worked

- **Structured output and the retry.** After at most one retry, 100% of replies
  matched the required format for both models, so the app never had to show a
  broken result.
- **Quote grounding.** 97% of Gemini's 314 quotes appeared word for word in the
  excerpt. The grounding check caught the rest and flags them to the marker.
- **Telling strong work from weak.** Gemini gave the strong control excerpt a
  higher average mark (75) than the excerpts with planted flaws (63), and gave
  the same band in 82% of repeated runs.

### What didn't

- **Methodology flaws were missed.** Of the 8 weaknesses Gemini missed, most
  were about evaluation and method: no baseline for a headline result, testing
  on the training data, calling precision "accuracy", and choosing a method
  without justifying it. These are among the most important flaws in a CS
  project.
- **Real quotes, wrong judgement.** Seven times (15 for Ollama), the model
  quoted the flawed sentence as a *strength*. On the password excerpt it praised
  the mislabelled "accuracy" figure with high confidence.
- **Marks slipped into the Student Coach** in 1 plan (Gemini) and 2 (Ollama),
  despite a rule against it.
- **Automatic scoring overstated recall** (89% before my manual check, 58%
  after), so a human check of the evaluation itself was essential.

### Cloud vs local

Gemini was better on every quality measure and about seven times faster (4 s
vs 30 s per criterion). The local model failed the grounding target (91%),
caught only 32% of weaknesses, and its comments often repeated generic rubric
wording. Its advantage is privacy: no student text leaves the machine. For a
real deployment that trade-off would need a decision from the university.

### What this means for the design

A verified quote proves the evidence exists, not that the judgement is right.
That is why the app only drafts: the marker chooses every band and the final
mark, edits the text, and accepts each criterion. Rules the model must never
break, such as not mentioning marks, should be enforced by code checks, as
grounding is, rather than relying on the prompt alone.

### What I would change next

1. Add explicit prompt rules for the missed flaws: check for a baseline,
   held-out test data, correct metric names and a justified method.
2. Add a code check that rejects Student Coach plans mentioning marks.
3. Try a second "critic" pass that reviews the draft for missed flaws.
4. Test on a larger set of excerpts written by humans, since mine were
   AI-generated to a plan.
