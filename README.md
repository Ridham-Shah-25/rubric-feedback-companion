# Rubric Feedback Companion

A prototype AI feedback assistant for MSc Computer Science project reports.
It drafts rubric-based feedback that a marker edits and approves, and turns
the approved feedback into an action plan for the student.

> **Live demo:** [rubric-feedback-companion.streamlit.app](https://rubric-feedback-companion.streamlit.app/) (runs on saved model responses, so no live API calls are made)
>
> All excerpts are **synthetic**. The rubric is adapted from King's College London's
> public [Generic Marking Criteria](https://www.kcl.ac.uk/assets/policyzone/assessment/college-marking-framework.pdf)
> (Level 7); it is **not** an official KCL project rubric.

## Aim

Can an LLM help a marker write consistent, evidence-based feedback against a
university rubric without taking over the marker's academic judgement? And how
would we know whether it is any good?

## What it does

| Tab | Who it's for | What happens |
|---|---|---|
| **Staff Companion** | Marker | For each of the 4 rubric criteria, the AI suggests a band and step, lists strengths and improvements (each backed by a quote from the student's text) and next steps. The marker edits the text, chooses the band and the final mark, accepts each criterion, and exports the feedback (layout based on the KCL marking template). **The AI never sets the mark.** |
| **Student Coach** | Student | Turns the *marker-approved* feedback into up to 5 prioritised actions and questions to take to their supervisor. It never mentions marks. |

**Staff Companion:** the AI's suggested band, the evidence it cited (✅ = quote found in the excerpt) and editable feedback.

![Staff Companion](docs/screenshots/staff_companion.png)

**Student Coach:** the accepted feedback turned into prioritised actions.

![Student Coach](docs/screenshots/student_coach.png)

## How it works

```
rubric (King's wording) ─┐
feedback template ───────┼─► prompt template ─► LLM (Gemini | Ollama | Cached)
student excerpt ─────────┘                          │
                                                    ▼
                         JSON reply ─► pydantic validation ──invalid──► retry once, with the errors
                                                    │
                                                    ▼
                         grounding check: is every quote really in the excerpt?
                                                    │
                                                    ▼
                         marker reviews, edits, decides ─► Student Coach
```

**Design decisions**

- **Rubric wording goes into the prompt verbatim**, so the model judges against King's
  band descriptors rather than its own idea of quality.
- **Every claim must quote the student's text word for word.** Code then checks each
  quote really appears in the excerpt (`src/rfc/grounding.py`); unverified quotes are
  flagged to the marker. This catches invented evidence.
- **Structured output, validated in code.** Replies must match a pydantic schema
  (`src/rfc/schemas.py`), including "the suggested step must belong to the suggested
  band". An invalid reply is sent back to the model once, with the specific errors.
- **Human in the loop by design.** The suggested band is shown as a suggestion; the
  marker's band and mark start empty.
- **One interface, three providers.** Gemini (free-tier cloud API), Ollama (local,
  `qwen2.5:7b`) and a cached provider that replays saved responses, so the public demo
  makes no live calls.

## Prompts

Prompts live in [`prompts/`](prompts/) as YAML, one per audience:

- `staff_criterion.yaml`: role, tone and 8 numbered rules (judge against the
  descriptors, stay within the criterion, don't assume missing sections are missing,
  verbatim quotes only, valid band and step, the marker decides, concrete feed-forward,
  don't invent problems in strong work).
- `student_coach.yaml`: a supportive coach that uses only the approved feedback,
  prioritises, gives one concrete action per issue and never mentions marks.

Each rule maps to a check: the quote rule to the grounding check, the band rule to
schema validation, and the "strong work" rule to a strong control excerpt in the evaluation.

## Evaluation

10 synthetic excerpts (300–500 words) with 19 planted weaknesses across all 4
criteria, plus one strong control excerpt with none. Every planted weakness was
checked by hand. Full report: [`reports/eval_gate.md`](reports/eval_gate.md).

| Metric | Gemini `gemini-3.5-flash-lite` | Ollama `qwen2.5:7b` |
|---|---|---|
| Schema-valid after one retry | 100% | 100% |
| Quotes found verbatim in the excerpt | 97% (314 quotes) | 91% |
| Planted weaknesses caught (manual check) | **58%** (11/19) | 32% (6/19) |
| Planted flaw quoted as a *strength* | 7 | 15 |
| Same band across 3 runs | 82% | not measured |
| Mean step: strong control vs flawed excerpts | 75 vs 63 | 78 vs 72 |
| Median time per criterion | 2 s | 29 s |

**In short:** reliable at the mechanics (format, real quotes), not yet at judgement.
It mostly missed methodology flaws (no baseline, evaluating on training data,
calling precision "accuracy", unjustified method choice), and sometimes praised the
flawed sentence. A verified quote proves the evidence exists, not that the judgement
is right, which is why the marker stays in control. More in the
[interpretation](reports/interpretation.md) and the
[observations log](reports/observations.md).

## Repository layout

```
app/streamlit_app.py      Streamlit app (Staff Companion + Student Coach)
src/rfc/
  rubric.py               load + validate the rubric and template
  prompts.py              fill prompt templates (descriptors verbatim)
  providers.py            Gemini, Ollama, Cached, Recording, CacheFirst
  schemas.py              pydantic output models
  grounding.py            verbatim quote check
  pipeline.py             generate -> validate -> retry -> grounding
  evaluate.py             metrics + report writer
  export.py               Markdown export of approved feedback
prompts/                  staff_criterion.yaml, student_coach.yaml
data/                     rubric, template, 10 excerpts, ground_truth.json, cached responses
scripts/                  run_excerpt.py (one excerpt), run_eval.py (full evaluation)
reports/                  eval_gate.md, recall_review.csv, interpretation.md, observations.md
tests/                    pytest, including a headless click-through of the app
docs/screenshots/         images used in this README
```

## Running locally

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # add a free Gemini key; set ALLOW_LIVE=1 for live models
streamlit run app/streamlit_app.py
pytest
```

Without a key the app runs in demo mode on the saved responses. For the local
model, install [Ollama](https://ollama.com) and run `ollama pull qwen2.5:7b`.

```bash
python scripts/run_excerpt.py 01 --provider gemini --student   # one excerpt in the terminal
python scripts/run_eval.py --providers gemini --runs 3          # full evaluation (resumable)
python scripts/run_eval.py --report-only                        # rebuild the report
```

## Limitations

- **Synthetic data only.** The 10 excerpts were written by an AI model (Claude) to my
  weakness plan, not by students. They may be cleaner and more uniform than real work,
  and the planted flaws may be easier to spot than real ones. The tool has not been
  tested on real student reports.
- **Small evaluation.** 10 excerpts and 19 weaknesses, so one result moves the
  percentages a lot.
- **Excerpts, not whole reports.** The model sees 300–500 words; real marking judges
  the full project.
- **One reviewer.** Whether a weakness was caught was judged by me, not by
  experienced markers.
- **Adapted rubric.** Based on King's generic Level 7 criteria, not a rubric from the
  KCL Computer Science department.
- **Free-tier models change.** Gemini model versions and availability change, so
  results may not reproduce exactly.

## Next steps

- **Test on real reports.** Consented, anonymised student reports, with experienced
  markers judging whether the feedback is accurate and useful.
- **Improve methodology checks.** The model mostly missed methodology flaws; try
  criterion-specific checklists in the prompt and measure recall again.
- **Paste-your-own-excerpt mode, locally only.** Run live models on new text behind the
  same validation and grounding checks. The public demo stays on saved responses, so no
  student work or API key is exposed.

## Data

All excerpts, feedback and evaluation data are synthetic. No real student work,
names or marks are used. Most citations inside the excerpts are fictional.
