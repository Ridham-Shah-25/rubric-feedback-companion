# Rubric Feedback Companion

> Live demo: _TBD_ (runs in cached mode, no live API calls)

## Aim
_TODO_

## Design
- **Staff Companion**: AI drafts feedback per rubric criterion; the marker edits
  and approves. The AI never sets the final mark.
- **Student Coach**: feedback becomes a prioritised action plan plus questions
  for the supervisor.
- Prompt library in YAML; rubric band descriptors inserted word for word.
- JSON output validated with pydantic, one retry with the error passed back.
- Grounding check: every claim must cite a verbatim quote, verified in code.
- Providers behind one interface: Gemini (free-tier cloud), Ollama (local), Cached (public demo).

## Repo layout
```
app/streamlit_app.py   Streamlit app (Staff Companion + Student Coach tabs)
src/rfc/               rubric, prompts, providers, schemas, pipeline, evaluate
prompts/               staff_criterion.yaml, student_coach.yaml
data/                  synthetic rubric, feedback template, excerpts, ground truth, cache
scripts/run_eval.py    evaluation -> reports/eval_gate.md
tests/                 schema, grounding, prompt-rendering tests
```

## Running locally
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env   # add your key if using a live provider
streamlit run app/streamlit_app.py
pytest
```

## Results
See [reports/eval_gate.md](reports/eval_gate.md).

## Limitations
_TODO_

## Data
All excerpts, feedback and the rubric are synthetic. No real student data.
