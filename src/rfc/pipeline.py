"""generate -> validate -> retry once with the error -> grounding check.

The AI only drafts. suggested_band/suggested_step are suggestions; the marker
sets the final mark in the app.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from pydantic import BaseModel, ValidationError

from rfc.grounding import GroundingResult, check_quotes
from rfc.prompts import load_prompt, render_staff, render_student
from rfc.providers import BaseProvider, ProviderResponse
from rfc.rubric import Rubric, load_rubric, load_template
from rfc.schemas import StaffCriterionFeedback, StudentPlan

RETRY_TEMPLATE = """{user}

---
Your previous reply could not be accepted.

<previous_reply>
{previous}
</previous_reply>

Problems found:
{errors}

Reply again with corrected JSON only, matching the schema."""


@dataclass
class Generation:
    """Outcome of asking for one schema-valid object (with at most one retry)."""

    parsed: BaseModel | None
    attempts: int                      # 1 = first try, 2 = needed the retry
    error: str | None                  # set if still invalid after the retry
    responses: list[ProviderResponse] = field(default_factory=list)

    @property
    def valid_first_try(self) -> bool:
        return self.parsed is not None and self.attempts == 1

    @property
    def latency_s(self) -> float:
        return sum(r.latency_s for r in self.responses)


def _format_errors(e: ValidationError) -> str:
    return "\n".join(
        f"- {'.'.join(str(p) for p in err['loc']) or '(whole reply)'}: {err['msg']}"
        for err in e.errors()
    )


def generate_validated(
    provider: BaseProvider,
    system: str,
    user: str,
    schema: type[BaseModel],
    context: dict | None = None,
    run: int = 0,
    max_attempts: int = 2,
) -> Generation:
    """Call the provider; if the reply fails validation, retry once with the errors."""
    responses: list[ProviderResponse] = []
    prompt = user
    error = None
    for attempt in range(1, max_attempts + 1):
        try:
            resp = provider.complete(system, prompt, schema, run=run)
        except Exception as e:  # API down, timeout, cache miss: report, don't crash
            code = getattr(e, "code", "")
            return Generation(None, attempt, f"provider error {code}: {str(e)[:200]}", responses)
        responses.append(resp)
        try:
            parsed = schema.model_validate_json(resp.text, context=context)
            return Generation(parsed, attempt, None, responses)
        except ValidationError as e:
            error = _format_errors(e)
            prompt = RETRY_TEMPLATE.format(user=user, previous=resp.text, errors=error)
    return Generation(None, max_attempts, error, responses)


@dataclass
class StaffResult:
    criterion_id: str
    generation: Generation
    grounding: GroundingResult | None

    @property
    def feedback(self) -> StaffCriterionFeedback | None:
        return self.generation.parsed


def run_staff(
    provider: BaseProvider,
    excerpt: str,
    criterion_id: str,
    rubric: Rubric | None = None,
    template: dict | None = None,
    run: int = 0,
) -> StaffResult:
    """Draft feedback for one criterion and check its quotes against the excerpt."""
    rubric = rubric or load_rubric()
    template = template or load_template()
    prompt = load_prompt("staff_criterion")
    system, user = render_staff(prompt, rubric, template, criterion_id, excerpt)
    gen = generate_validated(
        provider, system, user, prompt.output_schema, context={"rubric": rubric}, run=run
    )
    grounding = check_quotes(gen.parsed.quotes(), excerpt) if gen.parsed else None
    return StaffResult(criterion_id, gen, grounding)


def run_staff_all(
    provider: BaseProvider, excerpt: str, rubric: Rubric | None = None, run: int = 0
) -> list[StaffResult]:
    rubric = rubric or load_rubric()
    template = load_template()
    return [run_staff(provider, excerpt, c.id, rubric, template, run) for c in rubric.criteria]


def feedback_body(fb: StaffCriterionFeedback) -> str:
    """Editable plain-text version of one criterion's draft (what the marker edits).

    Bands and steps are deliberately left out: the coach never talks about marks.
    """
    lines = ["Strengths:"]
    lines += [f'- {p.point} (quote: "{p.quote}")' for p in fb.strengths]
    lines.append("Improvements:")
    lines += [f'- {p.point} (quote: "{p.quote}")' for p in fb.improvements]
    lines.append("Next steps:")
    lines += [f"- {a}" for a in fb.feed_forward_actions]
    return "\n".join(lines)


def approved_text(sections: list[tuple[str, str]], rubric: Rubric) -> str:
    """Join (criterion_id, marker-approved text) pairs into the Student Coach input."""
    return "\n\n".join(
        f"## {rubric.criterion(cid).name} ({cid})\n{text.strip()}" for cid, text in sections
    )


def feedback_to_text(feedback: list[StaffCriterionFeedback], rubric: Rubric) -> str:
    """Approved text built from unedited drafts (same result as accepting them as-is)."""
    return approved_text([(fb.criterion, feedback_body(fb)) for fb in feedback], rubric)


def run_student_text(
    provider: BaseProvider, feedback_text: str, rubric: Rubric | None = None, run: int = 0
) -> Generation:
    """Student Coach on marker-approved feedback text (possibly edited by the marker)."""
    rubric = rubric or load_rubric()
    prompt = load_prompt("student_coach")
    system, user = render_student(prompt, rubric, feedback_text)
    return generate_validated(provider, system, user, StudentPlan, run=run)


def run_student(
    provider: BaseProvider,
    feedback: list[StaffCriterionFeedback],
    rubric: Rubric | None = None,
    run: int = 0,
) -> Generation:
    rubric = rubric or load_rubric()
    return run_student_text(provider, feedback_to_text(feedback, rubric), rubric, run)
