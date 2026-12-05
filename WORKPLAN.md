# Work plan: who does what

> ⚠️ Private working file. **Delete before making the repo public.**

**How the work is split:** I (Ridham) do anything an interviewer could ask about
or that needs judgement: which weaknesses to plant, prompt wording, the
grounding check, what the results mean, anything tied to my accounts.
Claude does the plumbing: schemas, providers, UI, eval code, tests, CI,
README skeleton.

My total time: about **6–8 hours**.

Legend: ✅ done · ⬜ to do · 👉 next up

---

## Phase 0: Setup

| Status | Owner | Task | Time | Why it's mine / notes |
|---|---|---|---|---|
| ✅ | Claude | Repo skeleton, CI, venv, push to GitHub (private) | — | |
| ✅ | **Me** | Find the job **closing date** and where it was posted | 5 min | Decides whether we build at all. If < ~5 days away, apply now without the demo |
| ✅ | **Me** | Get a free **Gemini API key** (Google AI Studio). `cp .env.example .env`, paste key | 10 min | My account |
| ✅ | **Me** | `ollama pull qwen2.5:7b` | 5 min (download ~4.7 GB) | My machine |

## Phase 1: Data

| Status | Owner | Task | Time | Why it's mine / notes |
|---|---|---|---|---|
| ✅ | Claude | `rubric_sample.yaml` from King's Marking Framework (Level 7, verbatim) | — | |
| ✅ | Claude | `feedback_template.yaml` from Appendix C | — | |
| ✅ | Claude | Menu of 16 weaknesses in `data/weakness_plan.md` | — | |
| ✅ | **Me** | Review the rubric, especially the 4 `cs_focus` notes (the only wording Claude wrote). Add the PDF's public URL at `url: TODO` | 20 min | Would a CS marker agree with it? |
| ✅ | **Me** | **Fill in `data/weakness_plan.md`**: topic + 1–3 weaknesses for each of 10 excerpts, #10 is a strong control | 45 min | **Most important decision.** The whole evaluation is measured against it |
| ✅ | Claude | Write the 10 excerpts + `ground_truth.json` from my plan (+ `tests/test_data.py`) | — | |
| ✅ | **Me** | Read every excerpt: is each weakness really there and fair to detect? | 40 min | If the answer key is wrong, every result is wrong |

## Phase 2: Core pipeline

| Status | Owner | Task | Time | Why it's mine / notes |
|---|---|---|---|---|
| ✅ | Claude | `schemas.py`, `providers.py` (Gemini, Ollama, Cached, Recording; retry on 429/503) + tests | — | |
| ✅ | Claude | `tests/test_grounding.py`: test cases written first, as my target | — | |
| ✅ | Claude (I review) | **Write `grounding.py`** (~30 lines) until the tests pass; Claude wrote it, then walked me through it | 15 min | Best talking point: "how do you stop the AI inventing evidence?" Must be able to write it from memory |
| ✅ | **Me** | **Write first version of both prompts** (`staff_criterion.yaml`, `student_coach.yaml`). Checklist + placeholders in `prompts/README.md` | 1–1.5 hrs | Will be asked "how did you handle prompts?" Honest answer must be "I wrote them" |
| ✅ | Claude | Review my prompts; write `prompts.py` and `pipeline.py` (validate → retry → grounding) + `scripts/run_excerpt.py` | — | |
| ✅ | Both | Claude walks me through the retry logic; I run one excerpt end to end in the terminal | 20 min | `scripts/run_excerpt.py 01 --provider gemini --student` |

## Phase 3: App

| Status | Owner | Task | Time | Why it's mine / notes |
|---|---|---|---|---|
| ✅ | Claude | Streamlit app: criterion cards, edit/accept, suggested band labelled as suggestion, .md export, Student Coach tab, cached mode by default (+ headless app test, demo cache for excerpt 01) | — | |
| ✅ | **Me** | Click through it as a marker would; say what feels wrong | 20 min | Add `ALLOW_LIVE=1` to `.env`, then `.venv/bin/streamlit run app/streamlit_app.py` |

## Phase 4: Evaluation

| Status | Owner | Task | Time | Why it's mine / notes |
|---|---|---|---|---|
| ✅ | Claude | `evaluate.py` + `run_eval.py` (all metrics, resumable cache, recall review CSV, report writer) | — | |
| ✅ | Claude | Run the eval (Gemini + Ollama) | — | Ran in background; 0 failed calls |
| ✅ | Both | **Check weakness recall by hand**: keyword matching misses some catches and counts some false ones | 5 min | Claude proposed verdicts + reasons; I reviewed. Gemini 58%, Ollama 32% |
| 👉 | **Me** | **Write the interpretation** section of `eval_gate.md`: what worked, what didn't, why. Claude gives structure + reviews | 30 min | Shows evaluation judgement, like the T20 XGBoost-vs-LR finding |
| ⏭️ | **Me** | Skipped — Optional: one round of prompt tuning based on failures, rerun | 30 min | "I iterated" story |

## Phase 5: Ship

| Status | Owner | Task | Time | Why it's mine / notes |
|---|---|---|---|---|
| ✅ | Claude | README (aim, design, prompts, layout, running locally), CI check, secrets audit | — | Audit clean; commit email is personal (decide) |
| 👉 | **Me** | Write README **Limitations** in my own words (Claude suggests points, e.g. synthetic data written by an AI) | 20 min | |
| ⬜ | **Me** | Deploy to Streamlit Community Cloud (cached mode), add screenshots | 30 min | My account |
| ⬜ | **Me** | **Delete this file**, make repo public, pin it next to T20_Win_Probability_Model | 5 min | |

## Phase 6: Be ready to explain it

| Status | Owner | Task | Time |
|---|---|---|---|
| ⬜ | **Me** | Go through every file with Claude; explain each without looking | 1 hr |

Expect to be asked:
- How do you stop the model inventing evidence?
- What happens when the JSON is invalid?
- Why does the AI never set the mark?
- What did the evaluation show? What would you change?
- Why cache the public demo?
- Why Gemini + Ollama, and how do they compare?

## After the project (application)

| Status | Owner | Task |
|---|---|---|
| ⬜ | **Me** | Ask Claude to draft the 4 application answers (Q2 comes from the prompt design + grounding check) |
| ⬜ | Both | Evaluate the role and add it to the tracker (needs closing date + where it was posted) |
| ⬜ | **Me** | Settle the T20 Bowling Planner "LLM narration" line on the CV before applying |
