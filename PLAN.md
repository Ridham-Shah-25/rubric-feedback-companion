# Project plan: Rubric Feedback Companion

## Goal

A small working prototype of an AI feedback companion for final-year and MSc
Computer Science projects. It shows three things: building an LLM-powered web
app, prompt design, and honest evaluation.

**Out of scope:** logins, a database, real student data, PDF parsing,
fine-tuning, a React front end.

## How it works

```
rubric_sample.yaml ─┐
feedback_template ──┼─► prompt builder ─► Provider (Gemini | Ollama | Cached)
excerpt.txt ────────┘   (prompts/*.yaml)          │
                                                  ▼
                                raw JSON ─► pydantic validation ──fail──► retry once with the error
                                                  │
                                                  ▼
                                grounding check (are the quotes really in the excerpt?)
                                                  │
                        ┌─────────────────────────┴─────────────────────────┐
                        ▼                                                   ▼
              Staff Companion tab                                 Student Coach tab
      (edit / accept each criterion,                     (feedback → prioritised action plan
       suggested band is only a suggestion,               + questions for the supervisor)
       export final feedback as .md)
```

1. The app takes a student excerpt, the rubric and the feedback template.
2. The LLM drafts feedback per criterion. Every point must quote the excerpt word for word.
3. Code checks the output format (one retry) and that each quote really appears in the excerpt.
4. The marker edits and accepts. **The AI suggests a band; the marker sets the mark.**
5. The Student Coach turns feedback into an action plan.

## Repo layout

| Path | Purpose | Status |
|---|---|---|
| `data/rubric_sample.yaml` | 4 criteria × 6 bands, verbatim from King's Generic Marking Criteria (Level 7), plus CS notes | ✅ |
| `data/feedback_template.yaml` | Based on Marking Framework Appendix C | ✅ |
| `data/weakness_plan.md` | Which weaknesses are planted in which excerpt | ⬜ |
| `data/excerpts/` | 10 synthetic excerpts (300–500 words) | ⬜ |
| `data/ground_truth.json` | Planted weaknesses per excerpt (answer key for the eval) | ⬜ |
| `data/cache/` | Saved model outputs for the public demo | ⬜ |
| `prompts/staff_criterion.yaml` | Prompt: draft feedback for one criterion | ⬜ |
| `prompts/student_coach.yaml` | Prompt: feedback → action plan | ⬜ |
| `src/rfc/rubric.py` | Load + validate rubric/template | ✅ |
| `src/rfc/schemas.py` | Pydantic output models | ⬜ |
| `src/rfc/prompts.py` | Render prompt templates | ⬜ |
| `src/rfc/providers.py` | Gemini, Ollama, Cached behind one interface | ⬜ |
| `src/rfc/grounding.py` | Verbatim quote check | ⬜ |
| `src/rfc/pipeline.py` | generate → validate → retry → grounding | ⬜ |
| `src/rfc/evaluate.py` | Metrics + gate report writer | ⬜ |
| `app/streamlit_app.py` | Two-tab Streamlit app | ⬜ |
| `scripts/run_eval.py` | Runs the evaluation → `reports/eval_gate.md` | ⬜ |
| `tests/` | pytest | 🟡 |

## Rubric

- Source: King's College London Marking Framework (public). Criteria and band
  descriptors are copied verbatim from the Level 7 Generic Marking Criteria;
  steps from the PG Step-Marking Scheme; template from Appendix C.
- Labelled as **adapted, not an official KCL CS project rubric**.
- Criteria: Subject Knowledge & Understanding · Intellectual Skills ·
  Practical Skills incl. Digital Capabilities · Generic/Transferable Skills.
- Bands: A+ / A (Distinction), B (Merit), C (Pass), D (Marginal Fail), F+ (Fail).

## Output design

**Staff (per criterion):** `criterion, suggested_band, suggested_step,
evidence_quotes[], strengths[], improvements[], feed_forward_actions[],
confidence (low/med/high)`

**Student:** `priorities[{issue, criterion, why_it_matters, action}],
questions_for_supervisor[]`

Prompt rules:
- System prompt sets role and tone per audience (evidence-led for staff,
  encouraging and action-focused for students).
- The criterion and its band descriptors go into the prompt verbatim.
- Every claim cites a verbatim quote; code verifies it.
- JSON matching the schema; one retry with the validation error.
- The suggested band is labelled a suggestion; the marker decides.

## Providers

- **Gemini** (free tier): cloud API.
- **Ollama** (`qwen2.5:7b`, local, free).
- **Cached**: replays saved outputs; the default for the public demo and CI.

## Evaluation (`scripts/run_eval.py` → `reports/eval_gate.md`)

| Metric | Gate |
|---|---|
| Schema-valid rate (first try / after retry) | ≥ 95% after retry |
| Quote grounding | ≥ 95% |
| Weakness recall vs `ground_truth.json` (keyword match + manual check) | report, aim ≥ 70% |
| Band consistency (same excerpt × 3 runs) | report |
| Gemini vs Ollama: all of the above + latency | table |

Weak results are reported honestly. If short of time: cut consistency first,
never the grounding check or the report.

## Phases and owners

| Phase | Task | Owner | Status |
|---|---|---|---|
| 0 | Repo skeleton, CI, venv | Claude | ✅ |
| 0 | Gemini API key in `.env`; `ollama pull qwen2.5:7b` | Me | ⬜ |
| 1 | Rubric + template from the Marking Framework | Claude | ✅ |
| 1 | Review rubric, especially the `cs_focus` notes; add source URL | Me | ⬜ |
| 1 | Fill in `weakness_plan.md` | Me | ⬜ |
| 1 | Write 10 excerpts + `ground_truth.json` to the plan | Claude | ⬜ |
| 1 | Read every excerpt: is each weakness present and fair? | Me | ⬜ |
| 2 | `schemas.py`, `providers.py`, grounding test cases | Claude | ⬜ |
| 2 | Write `grounding.py` until tests pass | Me | ⬜ |
| 2 | Write first version of both prompts | Me | ⬜ |
| 2 | Review prompts; `prompts.py`, `pipeline.py` | Claude | ⬜ |
| 2 | Walk through retry logic; run one excerpt end to end | Both | ⬜ |
| 3 | Streamlit app (both tabs, cached mode) | Claude | ⬜ |
| 3 | Click through as a marker; give feedback | Me | ⬜ |
| 4 | `evaluate.py`, `run_eval.py` (`--save-cache`) | Claude | ⬜ |
| 4 | Run eval; check recall by hand; write interpretation | Me | ⬜ |
| 4 | Optional: one round of prompt tuning, rerun | Me | ⬜ |
| 5 | README, CI check, secrets audit | Claude | ⬜ |
| 5 | Write Limitations section; deploy to Streamlit Cloud; screenshots | Me | ⬜ |
| 6 | Be able to explain every file without looking | Me | ⬜ |

## Done when

- [ ] Live Streamlit link works in cached mode, with both tabs
- [ ] `pytest` passes in CI
- [ ] `reports/eval_gate.md` committed, with the provider comparison
- [ ] README covers aim, design, prompts, results, limitations, synthetic data
- [ ] No API keys in the repo
- [ ] Every file can be explained without looking
