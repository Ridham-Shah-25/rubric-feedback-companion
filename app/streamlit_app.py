"""Rubric Feedback Companion: Streamlit app, two tabs.

- Staff Companion: the AI drafts feedback per rubric criterion with cited quotes;
  the marker edits, chooses the band and accepts. The AI never sets the mark.
- Student Coach: marker-approved feedback -> prioritised action plan + questions
  for the supervisor.

Public deployment runs in cached mode (saved responses, no live API calls).
Locally, set ALLOW_LIVE=1 in .env to use Gemini or Ollama.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rfc.export import CriterionDecision, to_markdown  # noqa: E402
from rfc.pipeline import (  # noqa: E402
    approved_text,
    feedback_body,
    run_staff,
    run_student_text,
)
from rfc.providers import CachedProvider, get_provider  # noqa: E402
from rfc.rubric import load_rubric, load_template  # noqa: E402

st.set_page_config(page_title="Rubric Feedback Companion", page_icon="📝", layout="wide")

ALLOW_LIVE = os.getenv("ALLOW_LIVE", "0") == "1"
NOT_SET = "— choose —"


# ---------- data ---------------------------------------------------------------

@st.cache_resource
def load_static():
    gt = json.loads((ROOT / "data" / "ground_truth.json").read_text(encoding="utf-8"))["excerpts"]
    excerpts = {
        key: {**entry, "text": (ROOT / "data" / "excerpts" / entry["file"]).read_text(encoding="utf-8")}
        for key, entry in sorted(gt.items())
    }
    return load_rubric(), load_template(), excerpts


@st.cache_resource
def provider_for(name: str):
    return CachedProvider() if name == "cached" else get_provider(name)


RUBRIC, TEMPLATE, EXCERPTS = load_static()
BANDS = {b.id: b for b in RUBRIC.bands}
ALL_STEPS = [s for g in RUBRIC.marking_scheme["grades"] for s in g["steps"]]


def band_label(band_id: str) -> str:
    b = BANDS[band_id]
    return f"{b.id} · {b.grade}{' (' + b.label + ')' if b.label else ''} · {b.range}"


# ---------- sidebar --------------------------------------------------------------

with st.sidebar:
    if ALLOW_LIVE:
        st.header("Settings")
        provider_name = st.selectbox(
            "Model",
            ["cached", "gemini", "ollama"],
            format_func=lambda p: {"cached": "Demo (saved responses)", "gemini": "Gemini (cloud)",
                                   "ollama": "Ollama (local)"}[p],
        )
    else:
        provider_name = "cached"
        st.header("Demo mode")
        st.markdown(
            "This demo replays **saved responses** from Gemini (`gemini-3.5-flash-lite`), "
            "so no live AI calls are made. Running it locally lets you use Gemini or a local "
            "Ollama model live (see the README)."
        )

    st.divider()
    st.markdown(
        "**About**  \nA prototype AI feedback assistant for MSc Computer Science project reports. "
        "The rubric is adapted from King's College London's public Generic Marking Criteria "
        "(Level 7); it is not an official KCL project rubric.  \n\n"
        "All excerpts are **synthetic**. No real student work is used."
    )

provider = provider_for(provider_name)

# ---------- header & excerpt -------------------------------------------------------

st.title("Rubric Feedback Companion")
st.caption(
    "The AI drafts feedback against the rubric, citing the student's own words. "
    "**The marker edits, decides and approves. The AI never sets the mark.**"
)

key = st.selectbox(
    "Project excerpt",
    list(EXCERPTS),
    format_func=lambda k: f"{k} · {EXCERPTS[k]['topic']} ({EXCERPTS[k]['section']})",
)
excerpt = EXCERPTS[key]
with st.expander("Read the excerpt", expanded=False):
    st.markdown(excerpt["text"])

state_key = f"{key}:{provider_name}"
drafts = st.session_state.setdefault("drafts", {})

staff_tab, coach_tab = st.tabs(["🧑‍🏫 Staff Companion", "🎓 Student Coach"])

# ---------- Staff Companion ------------------------------------------------------------

with staff_tab:
    if st.button("Draft feedback for all criteria", type="primary", key=f"draft_{state_key}"):
        results = {}
        with st.status("Drafting feedback…", expanded=True) as status:
            for c in RUBRIC.criteria:
                st.write(f"{c.name}…")
                results[c.id] = run_staff(provider, excerpt["text"], c.id, RUBRIC, TEMPLATE)
            failed = [cid for cid, r in results.items() if r.feedback is None]
            status.update(
                label="Drafts ready" if not failed else f"Drafts ready ({len(failed)} failed)",
                state="complete" if not failed else "error",
                expanded=False,
            )
        drafts[state_key] = results
        for c in RUBRIC.criteria:  # reset marker state for a fresh draft
            r = results[c.id]
            st.session_state[f"text_{state_key}_{c.id}"] = feedback_body(r.feedback) if r.feedback else ""
            st.session_state[f"band_{state_key}_{c.id}"] = NOT_SET
            st.session_state[f"accept_{state_key}_{c.id}"] = False
        st.session_state.pop(f"plan_{state_key}", None)

    results = drafts.get(state_key)
    if not results:
        st.info("Choose an excerpt and click **Draft feedback** to see the AI's suggestions.")
    else:
        decisions: list[CriterionDecision] = []
        accepted_ids: set[str] = set()
        for c in RUBRIC.criteria:
            r = results[c.id]
            with st.container(border=True):
                st.subheader(c.name)
                if r.feedback is None:
                    st.error(f"The model could not produce valid feedback for this criterion.\n\n{r.generation.error}")
                    continue
                fb, g = r.feedback, r.grounding
                st.markdown(
                    f"**AI suggestion:** {band_label(fb.suggested_band)}, step {fb.suggested_step} "
                    f"· confidence *{fb.confidence}* — _a suggestion only; you decide the band._"
                )

                left, right = st.columns([3, 2])
                with left:
                    st.markdown("**Evidence the AI cited**")
                    for kind, points in (("Strength", fb.strengths), ("Improvement", fb.improvements)):
                        for p in points:
                            found = p.quote not in g.ungrounded
                            icon = "✅" if found else "⚠️"
                            st.markdown(f"{icon} **{kind}:** {p.point}  \n> _“{p.quote}”_")
                            if not found:
                                st.warning("This quote was **not found** in the excerpt. Check it before accepting.")
                    st.caption(
                        f"Quotes verified: {g.grounded}/{g.total} · "
                        f"{'valid first try' if r.generation.valid_first_try else 'needed one retry'} · "
                        f"{r.generation.latency_s:.1f}s"
                    )
                with right:
                    text = st.text_area(
                        "Feedback for the student (edit freely)",
                        key=f"text_{state_key}_{c.id}",
                        height=420,
                    )
                    band = st.selectbox(
                        "Your band for this criterion",
                        [NOT_SET] + list(BANDS),
                        key=f"band_{state_key}_{c.id}",
                        format_func=lambda b: b if b == NOT_SET else band_label(b),
                    )
                    accepted = st.checkbox("Accept this feedback", key=f"accept_{state_key}_{c.id}")
                decisions.append(CriterionDecision(
                    criterion_id=c.id,
                    text=text,
                    marker_band=None if band == NOT_SET else band,
                    ai_band=fb.suggested_band,
                    ai_step=fb.suggested_step,
                    edited=text.strip() != feedback_body(fb).strip(),
                ))
                if accepted:
                    accepted_ids.add(c.id)

        st.divider()
        st.subheader("Overall")
        col1, col2 = st.columns([1, 2])
        with col1:
            mark = st.selectbox(
                "Mark awarded (set by you)",
                [NOT_SET] + ALL_STEPS,
                key=f"mark_{state_key}",
                help="Step-marking: decide the grade first, then the step within it.",
            )
            module = st.text_input("Module", "MSc Individual Project (sample)", key=f"module_{state_key}")
        with col2:
            overall = st.text_area("Overall comments", key=f"overall_{state_key}", height=120)

        accepted_n = len(accepted_ids)
        st.caption(f"{accepted_n}/{len(RUBRIC.criteria)} criteria accepted.")
        md = to_markdown(
            RUBRIC,
            [d for d in decisions if d.criterion_id in accepted_ids],
            None if mark == NOT_SET else mark,
            overall,
            module=module,
            assessment_title="Final project report (excerpt)",
            task=f"{excerpt['topic']}: {excerpt['section']}",
        )
        st.download_button(
            "Export approved feedback (.md)",
            md,
            file_name=f"feedback_{key}.md",
            mime="text/markdown",
            disabled=accepted_n == 0,
        )

# ---------- Student Coach ----------------------------------------------------------------

with coach_tab:
    st.markdown(
        "Turns the **marker-approved** feedback into a short action plan for the student. "
        "It never mentions marks."
    )
    results = drafts.get(state_key)
    sections = []
    if results:
        sections = [
            (c.id, st.session_state.get(f"text_{state_key}_{c.id}", ""))
            for c in RUBRIC.criteria
            if results[c.id].feedback is not None and st.session_state.get(f"accept_{state_key}_{c.id}")
        ]
    if not sections:
        st.info("Accept at least one criterion in the **Staff Companion** tab first.")
    else:
        n = len(sections)
        st.caption(
            f"Using approved feedback for {n} {'criterion' if n == 1 else 'criteria'}. "
            "Priorities come from the **improvements and next steps**; strengths are not turned into tasks."
        )
        with st.expander("Feedback this plan is based on", expanded=True):
            for cid, text in sections:
                st.markdown(f"**{RUBRIC.criterion(cid).name}**")
                st.text(text.strip())
        if st.button("Create action plan", type="primary", key=f"coach_{state_key}"):
            with st.spinner("Writing the action plan…"):
                gen = run_student_text(provider, approved_text(sections, RUBRIC), RUBRIC)
                used_drafts = False
                if gen.parsed is None and provider_name == "cached":
                    # Demo has no live model: fall back to the plan for the unedited drafts.
                    unedited = [(cid, feedback_body(results[cid].feedback)) for cid, _ in sections]
                    fallback = run_student_text(provider, approved_text(unedited, RUBRIC), RUBRIC)
                    if fallback.parsed is not None:
                        gen, used_drafts = fallback, True
                st.session_state[f"plan_{state_key}"] = gen
                st.session_state[f"plan_drafts_{state_key}"] = used_drafts
        gen = st.session_state.get(f"plan_{state_key}")
        if gen is not None:
            if gen.parsed is None:
                if provider_name == "cached":
                    st.warning("No saved plan matches this feedback in the demo. Run locally with a live model.")
                else:
                    st.error(f"The model could not produce a valid plan.\n\n{gen.error}")
            else:
                plan = gen.parsed
                if st.session_state.get(f"plan_drafts_{state_key}"):
                    st.info(
                        "Demo mode: you edited the feedback, but saved plans only exist for the AI's "
                        "original drafts, so this plan is based on those. With a live model the plan "
                        "follows your edits."
                    )
                st.subheader("Your priorities")
                for i, p in enumerate(plan.priorities, 1):
                    with st.container(border=True):
                        st.markdown(f"**{i}. {p.issue}**  \n_{RUBRIC.criterion(p.criterion).name if p.criterion in {c.id for c in RUBRIC.criteria} else p.criterion}_")
                        st.markdown(f"**Why it matters:** {p.why_it_matters}  \n**What to do:** {p.action}")
                st.subheader("Questions for your supervisor")
                for q in plan.questions_for_supervisor:
                    st.markdown(f"- {q}")
