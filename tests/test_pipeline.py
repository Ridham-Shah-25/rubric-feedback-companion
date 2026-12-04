import json

from rfc import pipeline
from rfc.providers import BaseProvider, ProviderResponse
from rfc.rubric import load_rubric
from rfc.schemas import StaffCriterionFeedback

RUBRIC = load_rubric()
EXCERPT = (
    "The aim of this project is to explore how machine learning can be used to improve "
    "healthcare outcomes for patients. The split was stratified on the readmission label."
)


def good_reply(**overrides):
    data = {
        "criterion": "intellectual",
        "suggested_band": "C",
        "suggested_step": 55,
        "strengths": [{"point": "Careful split.", "quote": "The split was stratified on the readmission label"}],
        "improvements": [{"point": "Vague aim.", "quote": "explore how machine learning can be used"}],
        "feed_forward_actions": ["Rewrite the aim as a testable research question."],
        "confidence": "medium",
    }
    data.update(overrides)
    return json.dumps(data)


class ScriptedProvider(BaseProvider):
    """Returns the given replies in order and records the prompts it saw."""

    name, model = "scripted", "s-1"

    def __init__(self, replies):
        self.replies = list(replies)
        self.prompts = []

    def complete(self, system, user, schema, run=0):
        self.prompts.append(user)
        return ProviderResponse(self.replies.pop(0), self.name, self.model, latency_s=0.5)


def test_valid_first_try():
    prov = ScriptedProvider([good_reply()])
    r = pipeline.run_staff(prov, EXCERPT, "intellectual", RUBRIC)
    assert r.generation.valid_first_try and r.generation.attempts == 1
    assert r.grounding.rate == 1.0


def test_retry_sends_errors_back_then_succeeds():
    prov = ScriptedProvider([good_reply(suggested_step=72), good_reply()])
    r = pipeline.run_staff(prov, EXCERPT, "intellectual", RUBRIC)
    assert r.feedback is not None
    assert r.generation.attempts == 2 and not r.generation.valid_first_try
    retry_prompt = prov.prompts[1]
    assert "not a step of band C" in retry_prompt
    assert '"suggested_step": 72' in retry_prompt          # previous reply shown
    assert retry_prompt.startswith(prov.prompts[0])        # original task kept


def test_gives_up_after_one_retry():
    prov = ScriptedProvider(["not json", '{"criterion": "intellectual"}'])
    r = pipeline.run_staff(prov, EXCERPT, "intellectual", RUBRIC)
    assert r.feedback is None and r.grounding is None
    assert r.generation.attempts == 2 and r.generation.error
    assert len(prov.prompts) == 2


def test_invented_quote_is_flagged():
    reply = good_reply(improvements=[{"point": "No baseline.", "quote": "we did not compare against a baseline"}])
    r = pipeline.run_staff(ScriptedProvider([reply]), EXCERPT, "intellectual", RUBRIC)
    assert r.grounding.ungrounded == ["we did not compare against a baseline"]
    assert r.grounding.rate == 0.5


def test_latency_sums_attempts():
    prov = ScriptedProvider([good_reply(suggested_step=72), good_reply()])
    assert pipeline.run_staff(prov, EXCERPT, "intellectual", RUBRIC).generation.latency_s == 1.0


def test_student_feedback_text_hides_marks():
    fb = StaffCriterionFeedback.model_validate_json(good_reply())
    text = pipeline.feedback_to_text([fb], RUBRIC)
    assert "Intellectual Skills" in text and "Vague aim." in text
    assert "55" not in text and "suggested_band" not in text


def test_run_student_parses_plan():
    plan = json.dumps({
        "priorities": [{"issue": "Aim too broad", "criterion": "intellectual",
                        "why_it_matters": "Can't judge success", "action": "Write one research question"}],
        "questions_for_supervisor": ["Is 30-day readmission a good scope?"],
    })
    fb = StaffCriterionFeedback.model_validate_json(good_reply())
    gen = pipeline.run_student(ScriptedProvider([plan]), [fb], RUBRIC)
    assert gen.parsed.priorities[0].action == "Write one research question"


class FailingProvider(BaseProvider):
    name, model = "failing", "f-1"

    def complete(self, system, user, schema, run=0):
        err = RuntimeError("Deadline expired")
        err.code = 504
        raise err


def test_provider_error_is_reported_not_raised():
    r = pipeline.run_staff(FailingProvider(), EXCERPT, "intellectual", RUBRIC)
    assert r.feedback is None and r.grounding is None
    assert "provider error 504" in r.generation.error
