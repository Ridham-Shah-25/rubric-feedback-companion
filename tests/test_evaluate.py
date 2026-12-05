import csv
import json
from pathlib import Path

from rfc import evaluate as ev
from rfc import providers as p
from rfc.schemas import StudentPlan

GT = json.loads((Path(__file__).resolve().parents[1] / "data" / "ground_truth.json").read_text())["excerpts"]
W_I1 = GT["01"]["weaknesses"][0]   # vague aim
W_P3 = GT["01"]["weaknesses"][1]   # dropped rows


def fb(criterion, strengths=(), improvements=(), actions=("Do something concrete.",)):
    pt = lambda point, quote: {"point": point, "quote": quote}  # noqa: E731
    return {
        "criterion": criterion, "suggested_band": "C", "suggested_step": 55,
        "strengths": [pt(*s) for s in strengths] or [pt("ok", "some quote here")],
        "improvements": [pt(*i) for i in improvements] or [pt("minor", "another quote here")],
        "feed_forward_actions": list(actions), "confidence": "medium",
    }


def test_quotes_overlap():
    assert ev.quotes_overlap("every row containing a missing value was removed",
                             "To keep the analysis simple, every row containing a missing value was removed, reducing")
    assert not ev.quotes_overlap("the model", "the model was trained on lots of data")  # too short
    assert not ev.quotes_overlap("completely different sentence about caching", W_P3["evidence_quotes"][0])


def test_match_by_quote_under_right_criterion():
    fbs = {"practical": fb("practical", improvements=[("Bias risk.", "every row containing a missing value was removed")])}
    m = ev.match_weakness(W_P3, fbs)
    assert m == {"criterion": "practical", "via": "quote", "text": "Bias risk."}


def test_match_by_keyword_and_prefers_own_criterion():
    fbs = {
        "knowledge": fb("knowledge", improvements=[("The aim is too vague.", "a different quote entirely here")]),
        "intellectual": fb("intellectual", improvements=[("Aim not testable or specific.", "yet another quote text")]),
    }
    m = ev.match_weakness(W_I1, fbs)
    assert m["criterion"] == "intellectual" and m["via"] == "keyword"


def test_strengths_never_count_but_are_flagged():
    quote = W_I1["evidence_quotes"][0]
    fbs = {"intellectual": fb("intellectual", strengths=[("Clear aim.", quote)],
                              improvements=[("Add more references.", "unrelated quote text here")])}
    assert ev.match_weakness(W_I1, fbs) is None
    assert ev.praised_as_strength(W_I1, fbs)


def test_mentions_marks():
    ok = {"priorities": [{"issue": "Aim too broad", "criterion": "intellectual",
                          "why_it_matters": "Clarity", "action": "Rewrite it"}],
          "questions_for_supervisor": ["Is my scope right?"]}
    bad = json.loads(json.dumps(ok))
    bad["priorities"][0]["why_it_matters"] = "This could lift you to a Merit."
    assert not ev.mentions_marks(ok) and ev.mentions_marks(bad)


def staff_rec(ex, cid, run, band="C", step=55, feedback=None, valid=True, first=True, q=(2, 2)):
    return {"kind": "staff", "provider": "fake", "model": "f-1", "excerpt": ex, "criterion": cid,
            "run": run, "valid": valid, "valid_first_try": first, "latency_s": 2.0, "output_tokens": 100,
            "band": band, "step": step, "quotes_total": q[0], "quotes_grounded": q[1],
            "feedback": feedback}


def test_summary_and_report(tmp_path):
    gt = {"01": GT["01"], "10": GT["10"]}
    good = fb("intellectual", improvements=[("Vague aim, not testable.", W_I1["evidence_quotes"][0])])
    records = [
        staff_rec("01", "intellectual", 0, feedback=good),
        staff_rec("01", "intellectual", 1, band="B", step=62, feedback=good, first=False),
        staff_rec("01", "practical", 0, feedback=fb("practical"), q=(2, 1)),
        staff_rec("10", "intellectual", 0, band="A", step=75, feedback=fb("intellectual")),
        staff_rec("10", "intellectual", 1, band="A", step=72, feedback=fb("intellectual")),
        {"kind": "student", "provider": "fake", "model": "f-1", "excerpt": "01", "valid": True,
         "valid_first_try": True, "latency_s": 1.0,
         "plan": {"priorities": [{"issue": "x", "criterion": "intellectual", "why_it_matters": "y", "action": "z"}],
                  "questions_for_supervisor": ["q?"]}},
    ]
    rows = ev.review_rows(records, gt)
    assert [(r["weakness_id"], r["auto_found"]) for r in rows] == [("I1", "yes"), ("P3", "no")]

    s = ev.summarise(records, gt, rows)["fake"]
    assert s["valid_first_try"] == 4 / 5
    assert s["grounding"] == 9 / 10
    assert s["recall"] == 0.5 and s["recall_right_criterion"] == 0.5
    assert s["consistency"] == 0.5          # 01/intellectual changed band, 10/intellectual didn't
    assert s["mean_step_control"] == 75 and s["student_mark_mentions"] == 0

    # manual verdict overrides the automatic match
    rows[1]["manual_verdict"] = "yes"
    assert ev.summarise(records, gt, rows)["fake"]["recall"] == 1.0

    report = ev.write_report({"fake": s}, gt, tmp_path / "gate.md", {"date": "d", "excerpts": "01, 10", "runs": "2"})
    assert "| Quote grounding | ≥ 95% | 90% ❌" in report
    assert "## Interpretation" in report
    assert "Not written yet" in report


def test_review_merge_keeps_manual_verdicts(tmp_path):
    path = tmp_path / "review.csv"
    row = {f: "" for f in ev.REVIEW_FIELDS} | {"provider": "fake", "excerpt": "01", "weakness_id": "I1",
                                               "auto_found": "no", "manual_verdict": "yes", "notes": "caught it"}
    ev.write_review([row], path)
    fresh = [dict(row, manual_verdict="", notes="")]
    merged = ev.merge_review(fresh, path)
    assert merged[0]["manual_verdict"] == "yes" and merged[0]["notes"] == "caught it"
    with open(path, newline="") as f:
        assert list(csv.DictReader(f))[0]["notes"] == "caught it"


def test_cache_first_reuses_then_calls_live(tmp_path):
    class Live(p.BaseProvider):
        name, model, calls = "live", "l-1", 0

        def complete(self, system, user, schema, run=0):
            Live.calls += 1
            return p.ProviderResponse('{"x": 1}', "live", "l-1", latency_s=3.0)

    cf = p.CacheFirstProvider(Live(), cache_dir=tmp_path)
    cf.complete("s", "u", StudentPlan)
    again = cf.complete("s", "u", StudentPlan)
    assert Live.calls == 1 and (cf.hits, cf.misses) == (1, 1)
    assert again.provider == "live" and again.latency_s == 3.0   # original timing kept
