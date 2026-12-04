import pytest

from rfc.export import CriterionDecision, grade_for_step, to_markdown
from rfc.rubric import load_rubric

RUBRIC = load_rubric()


def decision(**kw):
    base = dict(criterion_id="intellectual", text="Strengths:\n- Clear split.", marker_band="B",
                ai_band="C", ai_step=55, edited=True)
    base.update(kw)
    return CriterionDecision(**base)


def test_grade_for_step():
    assert grade_for_step(RUBRIC, 65) == "Merit"
    assert grade_for_step(RUBRIC, 72) == "Distinction"
    with pytest.raises(ValueError):
        grade_for_step(RUBRIC, 66)


def test_markdown_follows_template_and_shows_marker_decision():
    md = to_markdown(RUBRIC, [decision()], 65, "Solid work overall.", "MSc Project", "Report", "Topic")
    assert md.startswith("# First-marker feedback")
    assert "**Module:** MSc Project" in md
    assert "**Mark Awarded:** 65 (Merit)" in md
    assert "### Intellectual Skills" in md
    assert "**Marker's band:** B" in md
    assert "AI suggestion: C / 55 · feedback edited by marker" in md
    assert "Solid work overall." in md


def test_markdown_when_mark_not_set():
    md = to_markdown(RUBRIC, [decision(marker_band=None, edited=False)], None, "", "M", "A", "T")
    assert "**Mark Awarded:** _not set_" in md
    assert "**Marker's band:** _not set_" in md
    assert "AI draft accepted unchanged" in md
