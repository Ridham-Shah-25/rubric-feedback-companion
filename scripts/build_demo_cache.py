"""Save Student Coach plans for every combination of accepted criteria, so the
demo's Coach tab works whichever criteria a visitor accepts (unedited).

Uses the saved run-0 Gemini drafts (no new staff calls) and only calls Gemini
for plans not saved yet, so it is resumable.

Usage: .venv/bin/python scripts/build_demo_cache.py
"""

from __future__ import annotations

import json
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rfc.pipeline import approved_text, feedback_body, run_staff, run_student_text  # noqa: E402
from rfc.providers import CacheFirstProvider, get_provider  # noqa: E402
from rfc.rubric import load_rubric, load_template  # noqa: E402


def main() -> None:
    gt = json.loads((ROOT / "data" / "ground_truth.json").read_text(encoding="utf-8"))["excerpts"]
    rubric, template = load_rubric(), load_template()
    provider = CacheFirstProvider(get_provider("gemini"))
    ids = [c.id for c in rubric.criteria]
    failed = 0
    for ex, entry in sorted(gt.items()):
        text = (ROOT / "data" / "excerpts" / entry["file"]).read_text(encoding="utf-8")
        drafts = {cid: run_staff(provider, text, cid, rubric, template).feedback for cid in ids}
        for k in range(1, len(ids) + 1):
            for subset in combinations(ids, k):  # rubric order, like the app
                sections = [(cid, feedback_body(drafts[cid])) for cid in subset if drafts[cid]]
                gen = run_student_text(provider, approved_text(sections, rubric), rubric)
                failed += gen.parsed is None
                print(f"{ex} {'+'.join(subset):45} {'ok' if gen.parsed else 'FAILED'}", flush=True)
                if gen.parsed is None:
                    print(f"    error: {(gen.error or "")[:200]}", flush=True)
    print(f"\ncache: {provider.hits} reused, {provider.misses} new calls, {failed} failed")


if __name__ == "__main__":
    main()
