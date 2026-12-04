import string

import pytest

from rfc.prompts import load_prompt, render_staff, render_student
from rfc.rubric import load_rubric, load_template
from rfc.schemas import StaffCriterionFeedback, StudentPlan

RUBRIC = load_rubric()
TEMPLATE = load_template()
EXCERPT = "We trained a model on {weird braces} data and got 91% accuracy."


@pytest.mark.parametrize("name,schema", [("staff_criterion", StaffCriterionFeedback), ("student_coach", StudentPlan)])
def test_prompts_load_and_are_filled_in(name, schema):
    p = load_prompt(name)
    assert p.output_schema is schema
    assert ">>" not in p.system and ">>" not in p.user, "unfilled >> blank"
    assert "TODO" not in p.system and "TODO" not in p.user
    assert "{" not in p.system and "}" not in p.system, "system prompt must not contain braces"


def test_staff_prompt_contains_verbatim_descriptors_and_excerpt():
    system, user = render_staff(load_prompt("staff_criterion"), RUBRIC, TEMPLATE, "intellectual", EXCERPT)
    c = RUBRIC.criterion("intellectual")
    for band_id, descriptor in c.bands.items():
        assert descriptor in user, band_id
    assert "B (Merit, 60-69; steps 68, 65, 62):" in user
    assert "D (Fail, Marginal Fail, 40-49; steps 48, 45, 42):" in user
    assert EXCERPT in user                     # braces in the excerpt are kept as-is
    assert c.cs_focus in user
    assert '"intellectual"' in user
    assert system == load_prompt("staff_criterion").system


def test_staff_prompt_has_no_leftover_placeholders():
    _, user = render_staff(load_prompt("staff_criterion"), RUBRIC, TEMPLATE, "knowledge", "plain text here")
    fields = [f for _, f, _, _ in string.Formatter().parse(user) if f]
    assert fields == []


def test_staff_prompt_only_includes_its_own_criterion():
    _, user = render_staff(load_prompt("staff_criterion"), RUBRIC, TEMPLATE, "knowledge", "x y z")
    other = RUBRIC.criterion("intellectual").bands["B"]
    assert other not in user


def test_student_prompt_lists_criteria_and_feedback():
    _, user = render_student(load_prompt("student_coach"), RUBRIC, "## Feedback\n- Add a baseline.")
    assert "- intellectual: Intellectual Skills" in user
    assert "Add a baseline." in user
