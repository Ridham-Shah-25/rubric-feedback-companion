"""Run one excerpt through the whole pipeline and print the result.

Usage:
    .venv/bin/python scripts/run_excerpt.py 01 --provider ollama
    .venv/bin/python scripts/run_excerpt.py 01 --provider gemini --criterion intellectual
    .venv/bin/python scripts/run_excerpt.py 01 --provider gemini --student
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rfc.pipeline import run_staff, run_student  # noqa: E402
from rfc.providers import get_provider  # noqa: E402
from rfc.rubric import load_rubric, load_template  # noqa: E402


def load_excerpt(key: str) -> tuple[dict, str]:
    gt = json.loads((ROOT / "data" / "ground_truth.json").read_text(encoding="utf-8"))["excerpts"]
    entry = gt[key.zfill(2)]
    return entry, (ROOT / "data" / "excerpts" / entry["file"]).read_text(encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("excerpt", help="excerpt number, e.g. 01")
    ap.add_argument("--provider", default=None, help="gemini | ollama | cached")
    ap.add_argument("--criterion", default=None, help="only this criterion id")
    ap.add_argument("--student", action="store_true", help="also run the Student Coach")
    ap.add_argument("--record", action="store_true", help="save responses to data/cache/")
    args = ap.parse_args()

    entry, excerpt = load_excerpt(args.excerpt)
    rubric, template = load_rubric(), load_template()
    provider = get_provider(args.provider, record=args.record)
    criteria = [args.criterion] if args.criterion else [c.id for c in rubric.criteria]

    print(f"Excerpt {args.excerpt}: {entry['topic']}  |  provider: {provider.name} ({provider.model})")
    planted = ", ".join(f"{w['id']} ({w['criterion']})" for w in entry["weaknesses"]) or "none (control)"
    print(f"Planted weaknesses: {planted}\n")

    approved = []
    for cid in criteria:
        r = run_staff(provider, excerpt, cid, rubric, template)
        g = r.generation
        print(f"=== {rubric.criterion(cid).name}  [{g.latency_s:.1f}s, attempts: {g.attempts}]")
        if r.feedback is None:
            print(f"  FAILED:\n{g.error}\n")
            continue
        fb = r.feedback
        print(f"  Suggested: {fb.suggested_band} / {fb.suggested_step}  (confidence: {fb.confidence})")
        for label, points in (("Strength", fb.strengths), ("Improve ", fb.improvements)):
            for p in points:
                mark = "✓" if p.quote not in r.grounding.ungrounded else "✗ NOT FOUND"
                print(f"  {label}: {p.point}\n            \"{p.quote}\" {mark}")
        for a in fb.feed_forward_actions:
            print(f"  Next step: {a}")
        print(f"  Grounding: {r.grounding.grounded}/{r.grounding.total}\n")
        approved.append(fb)

    if args.student and approved:
        gen = run_student(provider, approved, rubric)
        print(f"=== Student Coach  [{gen.latency_s:.1f}s, attempts: {gen.attempts}]")
        if gen.parsed is None:
            print(f"  FAILED:\n{gen.error}")
        else:
            for i, pr in enumerate(gen.parsed.priorities, 1):
                print(f"  {i}. [{pr.criterion}] {pr.issue}\n     Why: {pr.why_it_matters}\n     Do:  {pr.action}")
            for q in gen.parsed.questions_for_supervisor:
                print(f"  Ask supervisor: {q}")


if __name__ == "__main__":
    main()
