<!--
YOUR SECTION. Write in your own words; replace every TODO.
This file is pulled into eval_gate.md each time you run:
    .venv/bin/python scripts/run_eval.py --report-only
Aim for ~250-400 words. The facts below each heading are reminders from the
results, not text to copy.
-->

### Headline

TODO: one or two sentences: the single most important result.
<!-- facts: Gemini 58% recall vs 70% target; grounding 97%; valid 100%; Ollama 32% recall, 91% grounding -->

### What worked

TODO
<!-- facts: 100% schema-valid after retry for both; Gemini grounding 97% (314 quotes); Gemini gives the strong control excerpt a higher mean step (75) than flawed excerpts (63); band consistency 82% across 3 runs; Student Coach always valid -->

### What didn't

TODO
<!-- facts: Gemini missed 8/19, mostly methodology/evaluation flaws (I2 no baseline, I3 training-data evaluation, K3 accuracy vs precision, both I5 unjustified method, P2 over-engineering, G1 no limitations, 07 P1 untested claim); flawed evidence praised as a strength 7 times (Gemini) / 15 (Ollama); confident but wrong on excerpt 05; Coach mentioned marks in 1 (Gemini) / 2 (Ollama) plans; automatic keyword recall overstated results (89% -> 58%), so manual checking was essential. See reports/observations.md -->

### Cloud vs local

TODO
<!-- facts: Gemini 4 s/criterion vs Ollama 30 s; Ollama grounding 91% (fails gate); Ollama recall 32% with generic rubric-echo comments; control-vs-flawed step gap 12 (Gemini) vs 6 (Ollama); both free -->

### What this means for the design

TODO
<!-- e.g. why a verified quote is not a verified judgement; why the marker must stay in control; what that implies for how staff should use the tool -->

### What I would change next

TODO
<!-- e.g. prompt rules targeting the missed methodology flaws (explicitly check for baseline, held-out data, metric naming, justification of method); a second "critic" pass; larger and human-written evaluation set; more runs for Ollama -->
