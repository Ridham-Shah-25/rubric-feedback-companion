"""Run the evaluation and write reports/eval_gate.md.

Every response is saved to data/cache/<provider>/, so the run is resumable:
re-running only calls the model for prompts not answered yet. The Gemini
run-0 responses double as the public demo's cached responses.

Usage:
    # full run: Gemini, 3 runs per criterion (consistency)
    .venv/bin/python scripts/run_eval.py --providers gemini --runs 3
    # Ollama is slower (~35 s per call): 1 run is enough for the comparison
    .venv/bin/python scripts/run_eval.py --providers ollama --runs 1
    # after editing reports/recall_review.csv by hand: rebuild the report only
    .venv/bin/python scripts/run_eval.py --report-only
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rfc.evaluate import merge_review, review_rows, summarise, write_report, write_review  # noqa: E402
from rfc.pipeline import run_staff, run_student  # noqa: E402
from rfc.providers import CacheFirstProvider, RecordingProvider, get_provider  # noqa: E402
from rfc.rubric import load_rubric, load_template  # noqa: E402

REPORTS = ROOT / "reports"
RECORDS = REPORTS / "eval_records"          # one JSONL file per provider
REVIEW = REPORTS / "recall_review.csv"
REPORT = REPORTS / "eval_gate.md"


def load_ground_truth() -> dict:
    return json.loads((ROOT / "data" / "ground_truth.json").read_text(encoding="utf-8"))["excerpts"]


def staff_record(provider_name, model, ex, cid, run, r) -> dict:
    g, fb = r.generation, r.feedback
    return {
        "kind": "staff", "provider": provider_name, "model": model, "excerpt": ex,
        "criterion": cid, "run": run, "valid": fb is not None,
        "valid_first_try": g.valid_first_try, "attempts": g.attempts, "error": g.error,
        "latency_s": round(g.latency_s, 3) if g.responses else None,
        "output_tokens": sum(x.output_tokens or 0 for x in g.responses) or None,
        "band": fb.suggested_band if fb else None, "step": fb.suggested_step if fb else None,
        "confidence": fb.confidence if fb else None,
        "quotes_total": r.grounding.total if r.grounding else 0,
        "quotes_grounded": r.grounding.grounded if r.grounding else 0,
        "ungrounded": r.grounding.ungrounded if r.grounding else [],
        "feedback": fb.model_dump() if fb else None,
    }


def run_provider(name: str, runs: int, excerpts: list[str], fresh: bool, delay: float) -> list[dict]:
    gt = load_ground_truth()
    rubric, template = load_rubric(), load_template()
    live = get_provider(name)
    provider = RecordingProvider(live) if fresh else CacheFirstProvider(live)
    criteria = [c.id for c in rubric.criteria]
    total = len(excerpts) * len(criteria) * runs + len(excerpts)
    done, start, records = 0, time.time(), []

    def tick(label: str) -> None:
        nonlocal done
        done += 1
        rate = (time.time() - start) / done
        print(f"  [{done}/{total}] {label}  (~{rate * (total - done) / 60:.0f} min left)", flush=True)

    print(f"\n== {name} ({provider.model}): {len(excerpts)} excerpts x {len(criteria)} criteria x {runs} runs")
    for ex in excerpts:
        text = (ROOT / "data" / "excerpts" / gt[ex]["file"]).read_text(encoding="utf-8")
        run0 = {}
        for run in range(runs):
            for cid in criteria:
                r = run_staff(provider, text, cid, rubric, template, run=run)
                records.append(staff_record(name, provider.model, ex, cid, run, r))
                if run == 0:
                    run0[cid] = r.feedback
                status = f"{r.feedback.suggested_band}/{r.feedback.suggested_step}" if r.feedback else "FAILED"
                tick(f"{ex} {cid} run {run}: {status}")
                if delay:
                    time.sleep(delay)
        # Student Coach on the unedited run-0 drafts (= the demo's "accept all" path)
        if all(run0.values()):
            gen = run_student(provider, list(run0.values()), rubric)
            records.append({
                "kind": "student", "provider": name, "model": provider.model, "excerpt": ex,
                "valid": gen.parsed is not None, "valid_first_try": gen.valid_first_try,
                "error": gen.error, "latency_s": round(gen.latency_s, 3) if gen.responses else None,
                "plan": gen.parsed.model_dump() if gen.parsed else None,
            })
            tick(f"{ex} student coach: {'ok' if gen.parsed else 'FAILED'}")
        else:
            tick(f"{ex} student coach: skipped (a criterion failed)")
    if isinstance(provider, CacheFirstProvider):
        print(f"  cache: {provider.hits} reused, {provider.misses} new calls")
    return records


def load_records() -> list[dict]:
    records = []
    for f in sorted(RECORDS.glob("*.jsonl")):
        records += [json.loads(line) for line in f.read_text(encoding="utf-8").splitlines() if line]
    return records


def build_report(meta_runs: str | None = None) -> None:
    gt = load_ground_truth()
    records = load_records()
    if not records:
        sys.exit("No records yet: run without --report-only first.")
    rows = merge_review(review_rows(records, gt), REVIEW)
    write_review(rows, REVIEW)
    summary = summarise(records, gt, rows)
    excerpts = sorted({r["excerpt"] for r in records})
    runs = meta_runs or ", ".join(f"{p}: {s['runs']}" for p, s in summary.items())
    write_report(summary, gt, REPORT, {"date": date.today().isoformat(),
                                       "excerpts": ", ".join(excerpts), "runs": runs})
    (REPORTS / "eval_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"\nWrote {REPORT.relative_to(ROOT)}, {REVIEW.relative_to(ROOT)} and reports/eval_summary.json")
    for p, s in summary.items():
        print(f"  {p}: valid {s['valid_after_retry']:.0%} | grounding {s['grounding'] or 0:.0%} | "
              f"recall {s['recall'] or 0:.0%} | praised flaws {s['praised_flaws']}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--providers", nargs="+", default=["gemini"], help="gemini and/or ollama")
    ap.add_argument("--runs", type=int, default=3, help="runs per criterion (consistency)")
    ap.add_argument("--excerpts", nargs="*", default=None, help="e.g. 01 05 (default: all)")
    ap.add_argument("--fresh", action="store_true", help="ignore saved responses (still saves new ones)")
    ap.add_argument("--delay", type=float, default=0.0, help="seconds between calls (rate limits)")
    ap.add_argument("--report-only", action="store_true", help="rebuild the report from saved records")
    args = ap.parse_args()

    if not args.report_only:
        RECORDS.mkdir(parents=True, exist_ok=True)
        excerpts = [e.zfill(2) for e in args.excerpts] if args.excerpts else sorted(load_ground_truth())
        for name in args.providers:
            records = run_provider(name, args.runs, excerpts, args.fresh, args.delay)
            path = RECORDS / f"{name}.jsonl"
            path.write_text("\n".join(json.dumps(r) for r in records) + "\n", encoding="utf-8")
    build_report()


if __name__ == "__main__":
    main()
