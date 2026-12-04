"""Load the YAML prompt templates and fill in their {placeholders}.

`system` is returned unchanged; only `user` is filled in. Rubric band
descriptors are inserted word for word from data/rubric_sample.yaml.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

from rfc import schemas
from rfc.rubric import Rubric

PROMPTS_DIR = Path(__file__).resolve().parents[2] / "prompts"


@dataclass(frozen=True)
class PromptTemplate:
    name: str
    output_schema: type
    system: str
    user: str


def load_prompt(name: str, prompts_dir: Path = PROMPTS_DIR) -> PromptTemplate:
    data = yaml.safe_load((Path(prompts_dir) / f"{name}.yaml").read_text(encoding="utf-8"))
    return PromptTemplate(
        name=data["name"],
        output_schema=getattr(schemas, data["output_schema"]),
        system=data["system"].strip(),
        user=data["user"],
    )


def format_band_descriptors(rubric: Rubric, criterion_id: str) -> str:
    """One line per band, e.g. 'B (Merit, 60-69; steps 68, 65, 62): Takes a ...'."""
    criterion = rubric.criterion(criterion_id)
    lines = []
    for band in rubric.bands:
        grade = f"{band.grade}, {band.label}" if band.label else band.grade
        steps = ", ".join(str(s) for s in band.steps)
        lines.append(f"{band.id} ({grade}, {band.range}; steps {steps}): {criterion.bands[band.id]}")
    return "\n".join(lines)


def format_template_guidance(template: dict) -> str:
    return "\n".join(f"- {f['label']}: {f['guidance']}" for f in template["per_criterion"])


def render_staff(
    prompt: PromptTemplate, rubric: Rubric, template: dict, criterion_id: str, excerpt: str
) -> tuple[str, str]:
    c = rubric.criterion(criterion_id)
    user = prompt.user.format(
        criterion_id=c.id,
        criterion_name=c.name,
        criterion_description=c.description,
        criterion_includes="\n".join(f"- {item}" for item in c.includes),
        cs_focus=c.cs_focus,
        band_descriptors=format_band_descriptors(rubric, criterion_id),
        template_guidance=format_template_guidance(template),
        excerpt=excerpt.strip(),
    )
    return prompt.system, user.strip()


def render_student(prompt: PromptTemplate, rubric: Rubric, feedback_text: str) -> tuple[str, str]:
    user = prompt.user.format(
        criteria_list="\n".join(f"- {c.id}: {c.name}" for c in rubric.criteria),
        feedback=feedback_text.strip(),
    )
    return prompt.system, user.strip()
