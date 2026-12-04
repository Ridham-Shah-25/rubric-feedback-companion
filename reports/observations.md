# Observations log (before the formal evaluation)

Manual observations from early runs. Used to plan prompt tuning in Phase 4;
the evaluation measures whether each one is a pattern or a one-off.

| # | Date | Excerpt / criterion | Model | Observation | Type | Prompt rule involved |
|---|---|---|---|---|---|---|
| 1 | 2026-12-04 | 01 / intellectual | qwen2.5:7b (Ollama) | Praised the vague aim ("clear and relevant research aim") instead of flagging I1. Suggested A/78. | Missed weakness; band too generous | Staff rule 1 (judge against descriptors) |
| 2 | 2026-12-04 | 01 / intellectual | Gemini 3.8-flash, 3.5-flash-lite | Caught I1 and P3, but raised P3 (dropped rows, a *practical* weakness) under *intellectual*. | Criterion overlap | Staff rule 2 (scope) |
| 3 | 2026-12-04 | 01 / knowledge → Student Coach | Gemini 3.5-flash-lite | Criticised the literature review although the excerpt contains no literature review section; the Coach passed it on as a priority. | Invented problem (absent section judged as missing) | Staff rule 3 (limited evidence) |
| 4 | 2026-12-04 | 01 / Student Coach | Gemini 3.5-flash-lite | The dropped-rows issue appeared as two separate priorities (tagged intellectual and professional). | Duplicate priority | Student rule 2 (group related issues) |
| 5 | 2026-12-04 | 05 / intellectual | Gemini 3.5-flash-lite | Cited the "accuracy of 0.81" sentence (planted K3: it is precision) as a **strength** ("appropriate metrics"), and missed I5 (LSTM not justified). Confidence: high. | Flawed evidence praised; missed weakness; overconfident | Staff rule 1 (judging standard), rule 3 (confidence) |

Takeaway so far: quote grounding is reliable (all quotes verified), but a
verified quote does not guarantee a correct judgement. This supports keeping the
marker in the loop and is a candidate headline for the evaluation report.
