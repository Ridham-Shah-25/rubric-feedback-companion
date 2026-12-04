"""Export marker-approved feedback as Markdown, laid out like the first-marker
section of the King's Marking Framework template (Appendix C)."""

from __future__ import annotations

from dataclasses import dataclass

from rfc.rubric import Rubric


@dataclass
class CriterionDecision:
    criterion_id: str
    text: str                 # marker-approved (possibly edited) feedback
    marker_band: str | None   # band the marker chose (None = not chosen)
    ai_band: str              # what the AI suggested, kept for transparency
    ai_step: int
    edited: bool


def grade_for_step(rubric: Rubric, step: int) -> str:
    for g in rubric.marking_scheme["grades"]:
        if step in g["steps"]:
            return g["grade"]
    raise ValueError(f"{step} is not a step in {rubric.marking_scheme['name']}")


def to_markdown(
    rubric: Rubric,
    decisions: list[CriterionDecision],
    mark_awarded: int | None,
    overall_comments: str,
    module: str,
    assessment_title: str,
    task: str,
) -> str:
    mark = f"{mark_awarded} ({grade_for_step(rubric, mark_awarded)})" if mark_awarded is not None else "_not set_"
    lines = [
        "# First-marker feedback",
        "",
        f"**Module:** {module}  ",
        f"**Assessment Title:** {assessment_title}  ",
        f"**Question/Task:** {task}",
        "",
        f"**Mark Awarded:** {mark}  ",
        "_Set by the marker. AI suggestions are listed per criterion for transparency only._",
        "",
        "## Comments",
        "",
        overall_comments.strip() or "_No overall comments._",
        "",
    ]
    for d in decisions:
        c = rubric.criterion(d.criterion_id)
        band = d.marker_band or "_not set_"
        lines += [
            f"### {c.name}",
            "",
            f"**Marker's band:** {band}  ",
            f"AI suggestion: {d.ai_band} / {d.ai_step}"
            + (" · feedback edited by marker" if d.edited else " · AI draft accepted unchanged"),
            "",
            d.text.strip(),
            "",
        ]
    lines += [
        "---",
        f"_Drafted with an AI feedback assistant against {rubric.name}; "
        "reviewed, edited and approved by the marker._",
        "",
    ]
    return "\n".join(lines)
