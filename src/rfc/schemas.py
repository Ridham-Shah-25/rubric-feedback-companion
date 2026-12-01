"""Pydantic output models: the exact JSON shape the LLM must return.

The same classes are used three ways:
1. Their JSON schema is sent to the provider (structured output), so the model
   knows the shape.
2. Raw model output is parsed with `model_validate_json`; a ValidationError
   triggers one retry in the pipeline, with the error passed back.
3. `quotes()` collects every cited quote for the grounding check.

Pass the rubric as validation context to also check that the suggested step
belongs to the suggested band:
    StaffCriterionFeedback.model_validate_json(raw, context={"rubric": rubric})
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, ValidationInfo, model_validator

BandId = Literal["A+", "A", "B", "C", "D", "F+"]
Confidence = Literal["low", "medium", "high"]


class EvidencedPoint(BaseModel):
    """One claim about the work, backed by a verbatim quote from the excerpt."""

    point: str = Field(description="The claim, in one or two sentences.")
    quote: str = Field(
        description="A short, contiguous, word-for-word quote from the excerpt "
        "that supports the claim. No ellipses, no paraphrase."
    )


class StaffCriterionFeedback(BaseModel):
    """Draft feedback on ONE rubric criterion, for a marker to edit."""

    criterion: str = Field(description="The criterion id, e.g. 'intellectual'.")
    suggested_band: BandId = Field(
        description="Suggested band id. A suggestion only; the marker decides."
    )
    suggested_step: int = Field(
        description="Suggested step mark; must be one of the steps of the suggested band."
    )
    strengths: list[EvidencedPoint] = Field(min_length=1, max_length=3)
    improvements: list[EvidencedPoint] = Field(min_length=1, max_length=3)
    feed_forward_actions: list[str] = Field(
        min_length=1,
        max_length=3,
        description="Concrete next steps the student can take.",
    )
    confidence: Confidence = Field(
        description="How confident the suggestion is, given only an excerpt is visible."
    )

    @model_validator(mode="after")
    def _step_in_band(self, info: ValidationInfo) -> "StaffCriterionFeedback":
        rubric = (info.context or {}).get("rubric")
        if rubric is not None:
            steps = rubric.band(self.suggested_band).steps
            if self.suggested_step not in steps:
                raise ValueError(
                    f"suggested_step {self.suggested_step} is not a step of band "
                    f"{self.suggested_band}; allowed steps: {steps}"
                )
            if self.criterion not in {c.id for c in rubric.criteria}:
                raise ValueError(f"unknown criterion id {self.criterion!r}")
        return self

    def quotes(self) -> list[str]:
        return [p.quote for p in self.strengths + self.improvements]


class Priority(BaseModel):
    issue: str = Field(description="The problem, in plain language for a student.")
    criterion: str = Field(description="The criterion id it relates to.")
    why_it_matters: str
    action: str = Field(description="One concrete action the student can take.")


class StudentPlan(BaseModel):
    """Feedback turned into a prioritised action plan for the student."""

    priorities: list[Priority] = Field(
        min_length=1, max_length=5, description="Most important first."
    )
    questions_for_supervisor: list[str] = Field(min_length=1, max_length=5)
