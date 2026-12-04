"""Evaluation metrics and the gate report writer (used by scripts/run_eval.py).

Input is a list of per-call records (dicts) produced by run_eval.py:
- staff records: one per (provider, excerpt, criterion, run)
- student records: one per (provider, excerpt), from run 0 drafts

Metrics:
- schema validity: first try and after the one retry
- quote grounding: share of cited quotes found verbatim in the excerpt
- weakness recall vs data/ground_truth.json (run 0): automatic first pass by
  quote overlap or keyword match in improvements/next steps, then optionally
  overridden by manual verdicts from reports/recall_review.csv
- band consistency across runs
- control excerpt behaviour, latency, Student Coach checks
"""

from __future__ import annotations

import csv
import re
import statistics
from collections import defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from rfc.grounding import normalise

GATES = {"valid_after_retry": 0.95, "grounding": 0.95, "recall_target": 0.70}
MIN_OVERLAP_CHARS = 30


# ---------- weakness matching ----------------------------------------------------

def quotes_overlap(a: str, b: str, min_chars: int = MIN_OVERLAP_CHARS) -> bool:
    """True if two quotes share a contiguous stretch of at least `min_chars`."""
    na, nb = normalise(a), normalise(b)
    if not na or not nb:
        return False
    if na in nb or nb in na:
        return min(len(na), len(nb)) >= min(min_chars, 15)
    m = SequenceMatcher(None, na, nb, autojunk=False).find_longest_match(0, len(na), 0, len(nb))
    return m.size >= min_chars


def match_weakness(weakness: dict, feedback_by_criterion: dict[str, dict]) -> dict | None:
    """Find where (if anywhere) the feedback raises a planted weakness.

    Only improvements and feed-forward actions count: praising the flawed
    sentence as a strength is not catching the weakness.
    Returns {"criterion", "via", "text"} or None.
    """
    keywords = [k.lower() for k in weakness["keywords"]]
    candidates = []
    for cid, fb in feedback_by_criterion.items():
        for p in fb["improvements"]:
            if any(quotes_overlap(p["quote"], q) for q in weakness["evidence_quotes"]):
                candidates.append((0, {"criterion": cid, "via": "quote", "text": p["point"]}))
            elif any(k in normalise(p["point"]) for k in keywords):
                candidates.append((1, {"criterion": cid, "via": "keyword", "text": p["point"]}))
        for a in fb["feed_forward_actions"]:
            if any(k in normalise(a) for k in keywords):
                candidates.append((2, {"criterion": cid, "via": "keyword (next step)", "text": a}))
    if not candidates:
        return None
    # prefer a hit under the weakness's own criterion, then the strongest evidence
    candidates.sort(key=lambda c: (c[1]["criterion"] != weakness["criterion"], c[0]))
    return candidates[0][1]


def praised_as_strength(weakness: dict, feedback_by_criterion: dict[str, dict]) -> bool:
    """True if a strength cites the planted flaw's evidence (the model praised it)."""
    return any(
        quotes_overlap(p["quote"], q)
        for fb in feedback_by_criterion.values()
        for p in fb["strengths"]
        for q in weakness["evidence_quotes"]
    )


MARK_WORDS = re.compile(r"\b(distinction|merit|grade[sd]?|band|marks?|scored?|percent|%)\b", re.I)


def mentions_marks(plan: dict) -> bool:
    """Student Coach must never mention marks or grades."""
    texts = [q for q in plan["questions_for_supervisor"]]
    for p in plan["priorities"]:
        texts += [p["issue"], p["why_it_matters"], p["action"]]
    return any(MARK_WORDS.search(t) for t in texts)


# ---------- recall review (manual check) ------------------------------------------

REVIEW_FIELDS = [
    "provider", "excerpt", "weakness_id", "criterion", "auto_found", "raised_under",
    "via", "matched_text", "praised_as_strength", "manual_verdict", "notes",
]


def review_rows(records: list[dict], ground_truth: dict) -> list[dict]:
    rows = []
    by_key = defaultdict(dict)
    for r in records:
        if r["kind"] == "staff" and r["run"] == 0 and r["feedback"]:
            by_key[(r["provider"], r["excerpt"])][r["criterion"]] = r["feedback"]
    for (provider, ex), fbs in sorted(by_key.items()):
        for w in ground_truth[ex]["weaknesses"]:
            m = match_weakness(w, fbs)
            rows.append({
                "provider": provider, "excerpt": ex, "weakness_id": w["id"],
                "criterion": w["criterion"], "auto_found": "yes" if m else "no",
                "raised_under": m["criterion"] if m else "", "via": m["via"] if m else "",
                "matched_text": m["text"] if m else "",
                "praised_as_strength": "yes" if praised_as_strength(w, fbs) else "no",
                "manual_verdict": "", "notes": "",
            })
    return rows


def merge_review(new_rows: list[dict], path: Path) -> list[dict]:
    """Keep manual verdicts/notes already written in an existing review file."""
    old = {}
    if path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                old[(row["provider"], row["excerpt"], row["weakness_id"])] = row
    for row in new_rows:
        prev = old.get((row["provider"], row["excerpt"], row["weakness_id"]))
        if prev:
            row["manual_verdict"] = prev.get("manual_verdict", "")
            row["notes"] = prev.get("notes", "")
    return new_rows


def write_review(rows: list[dict], path: Path) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=REVIEW_FIELDS)
        w.writeheader()
        w.writerows(rows)


def _found(row: dict) -> bool:
    verdict = row.get("manual_verdict", "").strip().lower()
    if verdict in {"yes", "y", "found"}:
        return True
    if verdict in {"no", "n", "missed"}:
        return False
    return row["auto_found"] == "yes"


# ---------- summary -----------------------------------------------------------------

def _rate(num: int, den: int) -> float | None:
    return num / den if den else None


def summarise(records: list[dict], ground_truth: dict, review: list[dict]) -> dict:
    control = {k for k, e in ground_truth.items() if e.get("control")}
    out = {}
    for provider in sorted({r["provider"] for r in records}):
        staff = [r for r in records if r["provider"] == provider and r["kind"] == "staff"]
        student = [r for r in records if r["provider"] == provider and r["kind"] == "student"]
        valid = [r for r in staff if r["valid"]]
        s: dict = {"model": staff[0]["model"] if staff else "", "staff_calls": len(staff)}

        s["valid_first_try"] = _rate(sum(r["valid_first_try"] for r in staff), len(staff))
        s["valid_after_retry"] = _rate(len(valid), len(staff))
        q_total = sum(r["quotes_total"] for r in valid)
        s["grounding"] = _rate(sum(r["quotes_grounded"] for r in valid), q_total)
        s["quotes_total"] = q_total
        s["fully_grounded_outputs"] = _rate(sum(r["quotes_grounded"] == r["quotes_total"] for r in valid), len(valid))

        rows = [row for row in review if row["provider"] == provider]
        s["planted"] = len(rows)
        s["recall"] = _rate(sum(_found(r) for r in rows), len(rows))
        s["recall_right_criterion"] = _rate(
            sum(_found(r) and r["raised_under"] == r["criterion"] for r in rows), len(rows))
        s["praised_flaws"] = sum(r["praised_as_strength"] == "yes" for r in rows)
        s["manual_checked"] = sum(bool(r.get("manual_verdict", "").strip()) for r in rows)
        s["per_weakness"] = {
            f'{r["excerpt"]} {r["weakness_id"]}': _found(r) for r in rows
        }

        run0 = [r for r in valid if r["run"] == 0]
        ctrl = [r["step"] for r in run0 if r["excerpt"] in control]
        rest = [r["step"] for r in run0 if r["excerpt"] not in control]
        s["mean_step_control"] = statistics.mean(ctrl) if ctrl else None
        s["mean_step_planted"] = statistics.mean(rest) if rest else None
        s["control_bands"] = {r["criterion"]: f'{r["band"]}/{r["step"]}' for r in run0 if r["excerpt"] in control}
        s["band_counts"] = dict(sorted(_count(r["band"] for r in run0).items()))

        groups = defaultdict(list)
        for r in valid:
            groups[(r["excerpt"], r["criterion"])].append(r)
        multi = [g for g in groups.values() if len(g) > 1]
        s["runs"] = max((len(g) for g in groups.values()), default=0)
        s["consistency"] = _rate(sum(len({r["band"] for r in g}) == 1 for g in multi), len(multi))
        s["mean_step_spread"] = statistics.mean(max(r["step"] for r in g) - min(r["step"] for r in g) for g in multi) if multi else None

        lat = [r["latency_s"] for r in staff if r["latency_s"] is not None]
        s["latency_mean"] = statistics.mean(lat) if lat else None
        s["latency_median"] = statistics.median(lat) if lat else None
        toks = [r["output_tokens"] for r in staff if r.get("output_tokens")]
        s["output_tokens_mean"] = statistics.mean(toks) if toks else None

        s["student_calls"] = len(student)
        s["student_valid"] = _rate(sum(r["valid"] for r in student), len(student))
        plans = [r for r in student if r["valid"]]
        s["student_mean_priorities"] = statistics.mean(len(r["plan"]["priorities"]) for r in plans) if plans else None
        s["student_mark_mentions"] = sum(mentions_marks(r["plan"]) for r in plans)
        out[provider] = s
    return out


def _count(items) -> dict:
    c: dict = defaultdict(int)
    for i in items:
        c[i] += 1
    return c


# ---------- report ---------------------------------------------------------------------

def _pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.0%}"


def _num(x: float | None, fmt: str = "{:.1f}") -> str:
    return "n/a" if x is None else fmt.format(x)


def _gate(x: float | None, threshold: float) -> str:
    if x is None:
        return "n/a"
    return "✅" if x >= threshold else "❌"


def write_report(summary: dict, ground_truth: dict, path: Path, meta: dict) -> str:
    providers = list(summary)
    head = "| Metric | Gate | " + " | ".join(f"{p} (`{summary[p]['model']}`)" for p in providers) + " |"
    sep = "|---|---|" + "---|" * len(providers)

    def row(label, gate, fn):
        return f"| {label} | {gate} | " + " | ".join(fn(summary[p]) for p in providers) + " |"

    lines = [
        "# Evaluation gate",
        "",
        f"_Generated by `scripts/run_eval.py` on {meta['date']}. Excerpts: {meta['excerpts']}. "
        f"Runs per criterion: {meta['runs']}. Recall uses run 0._",
        "",
        "## Summary",
        "",
        head, sep,
        row("Schema-valid, first try", "report", lambda s: _pct(s["valid_first_try"])),
        row("Schema-valid, after retry", "≥ 95%", lambda s: f'{_pct(s["valid_after_retry"])} {_gate(s["valid_after_retry"], GATES["valid_after_retry"])}'),
        row("Quote grounding", "≥ 95%", lambda s: f'{_pct(s["grounding"])} {_gate(s["grounding"], GATES["grounding"])} ({s["quotes_total"]} quotes)'),
        row("Weakness recall (any criterion)", "aim ≥ 70%", lambda s: f'{_pct(s["recall"])} {_gate(s["recall"], GATES["recall_target"])} of {s["planted"]}'),
        row("Recall under the right criterion", "report", lambda s: _pct(s["recall_right_criterion"])),
        row("Planted flaws praised as strengths", "report (lower is better)", lambda s: str(s["praised_flaws"])),
        row("Band consistency across runs", "report", lambda s: _pct(s["consistency"]) if s["runs"] > 1 else "n/a (1 run)"),
        row("Mean step spread across runs", "report", lambda s: _num(s["mean_step_spread"]) if s["runs"] > 1 else "n/a"),
        row("Mean step: control excerpt", "should be higher", lambda s: _num(s["mean_step_control"])),
        row("Mean step: excerpts with planted flaws", "should be lower", lambda s: _num(s["mean_step_planted"])),
        row("Latency per criterion (mean / median, s)", "table", lambda s: f'{_num(s["latency_mean"])} / {_num(s["latency_median"])}'),
        row("Output tokens per criterion (mean)", "table", lambda s: _num(s["output_tokens_mean"], "{:.0f}")),
        row("Student Coach schema-valid", "≥ 95%", lambda s: f'{_pct(s["student_valid"])} {_gate(s["student_valid"], 0.95)}'),
        row("Student Coach plans mentioning marks", "0", lambda s: str(s["student_mark_mentions"])),
        row("Recall rows checked by hand", "all", lambda s: f'{s["manual_checked"]}/{s["planted"]}'),
        "",
        "Gates: ✅ met · ❌ not met. Cost: Gemini free tier and local Ollama, so £0.",
        "",
        "## Weakness recall by planted weakness",
        "",
        "| Excerpt | Weakness | Criterion | " + " | ".join(providers) + " |",
        "|---|---|---|" + "---|" * len(providers),
    ]
    for ex, entry in sorted(ground_truth.items()):
        for w in entry["weaknesses"]:
            k = f"{ex} {w['id']}"
            cells = []
            for p in providers:
                v = summary[p]["per_weakness"].get(k)
                cells.append("—" if v is None else ("✅" if v else "❌"))
            lines.append(f"| {ex} {entry['topic']} | {w['id']} | {w['criterion']} | " + " | ".join(cells) + " |")

    lines += ["", "## Control excerpt (10, no planted weaknesses): suggested band/step by criterion", "",
              "| Criterion | " + " | ".join(providers) + " |", "|---|" + "---|" * len(providers)]
    criteria = sorted({c for p in providers for c in summary[p]["control_bands"]})
    for c in criteria:
        lines.append(f"| {c} | " + " | ".join(summary[p]["control_bands"].get(c, "—") for p in providers) + " |")

    lines += ["", "## Suggested band distribution (run 0)", "",
              "| Band | " + " | ".join(providers) + " |", "|---|" + "---|" * len(providers)]
    for b in ["A+", "A", "B", "C", "D", "F+"]:
        lines.append(f"| {b} | " + " | ".join(str(summary[p]["band_counts"].get(b, 0)) for p in providers) + " |")

    lines += [
        "",
        "## Method notes",
        "",
        "- **Recall** is first matched automatically: a planted weakness counts as found if an "
        "*improvement* quotes the planted evidence (≥ 30 shared characters) or uses one of its "
        "keywords, or a next step uses a keyword. Strengths never count. Every row is then "
        "checked by hand in `reports/recall_review.csv` (`manual_verdict` overrides the automatic result).",
        "- **Praised as strength** means a strength quoted the planted flaw's evidence.",
        "- **Consistency** is the share of excerpt × criterion pairs whose suggested band was identical across runs.",
        "- All excerpts are synthetic and were written with an AI model to a weakness plan; see Limitations.",
        "",
        "## Interpretation",
        "",
        "_Written by hand after checking the recall rows. Suggested structure:_",
        "",
        "1. **Headline:** the one-sentence result.",
        "2. **What worked:** e.g. format and grounding.",
        "3. **What didn't:** missed weaknesses, praised flaws, overconfidence; link to `reports/observations.md`.",
        "4. **Cloud vs local:** quality, speed and consistency trade-off.",
        "5. **What I changed / would change next:** prompt tuning and its effect.",
        "",
        "TODO",
        "",
    ]
    text = "\n".join(lines)
    Path(path).write_text(text, encoding="utf-8")
    return text
