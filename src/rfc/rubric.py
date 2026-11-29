"""Load + validate the rubric and feedback template YAML from data/."""

from __future__ import annotations

from pathlib import Path

import yaml
from pydantic import BaseModel, model_validator

DATA_DIR = Path(__file__).resolve().parents[2] / "data"


class Band(BaseModel):
    id: str
    grade: str
    range: str
    steps: list[int]
    label: str | None = None


class Criterion(BaseModel):
    id: str
    name: str
    description: str
    includes: list[str]
    cs_focus: str
    bands: dict[str, str]  # band id -> verbatim descriptor


class Rubric(BaseModel):
    name: str
    level: int
    source: dict
    marking_scheme: dict
    bands: list[Band]
    criteria: list[Criterion]

    @model_validator(mode="after")
    def _consistent(self) -> "Rubric":
        band_ids = [b.id for b in self.bands]
        scheme_steps = {
            s for g in self.marking_scheme["grades"] for s in g["steps"]
        }
        for b in self.bands:
            bad = set(b.steps) - scheme_steps
            if bad:
                raise ValueError(f"band {b.id}: steps {bad} not in marking scheme")
        for c in self.criteria:
            if list(c.bands) != band_ids:
                raise ValueError(
                    f"criterion {c.id}: bands {list(c.bands)} != {band_ids}"
                )
        return self

    def criterion(self, criterion_id: str) -> Criterion:
        for c in self.criteria:
            if c.id == criterion_id:
                return c
        raise KeyError(criterion_id)

    def band(self, band_id: str) -> Band:
        for b in self.bands:
            if b.id == band_id:
                return b
        raise KeyError(band_id)


def load_rubric(path: Path | str = DATA_DIR / "rubric_sample.yaml") -> Rubric:
    with open(path, encoding="utf-8") as f:
        return Rubric.model_validate(yaml.safe_load(f))


def load_template(path: Path | str = DATA_DIR / "feedback_template.yaml") -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)
