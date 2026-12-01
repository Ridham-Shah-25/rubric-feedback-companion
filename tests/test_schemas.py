import json

import pytest
from pydantic import ValidationError

from rfc.rubric import load_rubric
from rfc.schemas import StaffCriterionFeedback, StudentPlan

RUBRIC = load_rubric()


def staff_payload(**overrides):
    data = {
        "criterion": "intellectual",
        "suggested_band": "B",
        "suggested_step": 65,
        "strengths": [{"point": "Clear data split.", "quote": "stratified on the readmission label"}],
        "improvements": [{"point": "Aim is vague.", "quote": "explore how machine learning can be used"}],
        "feed_forward_actions": ["Rewrite the aim as a testable research question."],
        "confidence": "medium",
    }
    data.update(overrides)
    return json.dumps(data)


def test_valid_staff_feedback_parses():
    fb = StaffCriterionFeedback.model_validate_json(staff_payload(), context={"rubric": RUBRIC})
    assert fb.suggested_band == "B"
    assert fb.quotes() == ["stratified on the readmission label", "explore how machine learning can be used"]


def test_step_must_belong_to_band():
    with pytest.raises(ValidationError, match="not a step of band B"):
        StaffCriterionFeedback.model_validate_json(
            staff_payload(suggested_step=72), context={"rubric": RUBRIC}
        )


def test_step_check_skipped_without_rubric_context():
    StaffCriterionFeedback.model_validate_json(staff_payload(suggested_step=72))


def test_unknown_band_rejected():
    with pytest.raises(ValidationError):
        StaffCriterionFeedback.model_validate_json(staff_payload(suggested_band="Distinction"))


def test_unknown_criterion_rejected_with_rubric():
    with pytest.raises(ValidationError, match="unknown criterion"):
        StaffCriterionFeedback.model_validate_json(
            staff_payload(criterion="style"), context={"rubric": RUBRIC}
        )


def test_every_point_needs_a_quote():
    bad = staff_payload(strengths=[{"point": "Good work."}])
    with pytest.raises(ValidationError, match="quote"):
        StaffCriterionFeedback.model_validate_json(bad)


def test_at_least_one_improvement():
    with pytest.raises(ValidationError):
        StaffCriterionFeedback.model_validate_json(staff_payload(improvements=[]))


def test_invalid_json_rejected():
    with pytest.raises(ValidationError):
        StaffCriterionFeedback.model_validate_json('{"criterion": "intellectual",')


def test_student_plan_parses():
    plan = StudentPlan.model_validate_json(json.dumps({
        "priorities": [{
            "issue": "Your aim is too broad.",
            "criterion": "intellectual",
            "why_it_matters": "Markers can't judge success without a clear aim.",
            "action": "Write one testable research question.",
        }],
        "questions_for_supervisor": ["Is predicting 30-day readmission a suitable scope?"],
    }))
    assert plan.priorities[0].criterion == "intellectual"


def test_schema_is_json_serialisable_for_providers():
    for model in (StaffCriterionFeedback, StudentPlan):
        json.dumps(model.model_json_schema())
