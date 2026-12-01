"""Target tests for src/rfc/grounding.py (YOU write grounding.py).

These tests are skipped until grounding.py defines `check_quote`. Run them with:
    .venv/bin/python -m pytest tests/test_grounding.py -v

The rules they encode (your spec):
- A quote is grounded if, after normalising, it appears CONTIGUOUSLY in the excerpt.
- Normalising means: case-insensitive; any run of whitespace (spaces, newlines,
  tabs) counts as one space; curly quotes/apostrophes count as straight ones;
  en/em dashes count as hyphens.
- Leading/trailing whitespace, ellipses ("..." or "…") and the punctuation
  . , ; : " ' are stripped from the ends of the quote before checking.
- An ellipsis in the MIDDLE of a quote means it was stitched together, so it
  is NOT grounded.
- Quotes shorter than 3 words (after stripping) are NOT grounded: too short to
  be evidence ("the model" appears everywhere).
- check_quotes(quotes, excerpt) returns a GroundingResult with:
    total (int), grounded (int), ungrounded (list[str], the original quotes),
    rate (float = grounded / total, and 0.0 when total == 0).
"""

import json
from pathlib import Path

import pytest

grounding = pytest.importorskip("rfc.grounding")
if not hasattr(grounding, "check_quote"):
    pytest.skip("grounding.py not implemented yet", allow_module_level=True)

from rfc.grounding import check_quote, check_quotes  # noqa: E402

EXCERPT = (
    "The aim of this project is to explore how machine learning can be used\n"
    "to improve healthcare outcomes for patients.  To keep the analysis simple,\n"
    "every row containing a missing value was removed. The student's model\n"
    "achieved 0.81 precision – a strong result."
)


# --- exact and normalised matches -------------------------------------------

def test_exact_substring():
    assert check_quote("every row containing a missing value was removed", EXCERPT)


def test_line_breaks_and_double_spaces_ignored():
    assert check_quote("can be used to improve healthcare outcomes", EXCERPT)
    assert check_quote("for patients. To keep the analysis simple", EXCERPT)


def test_case_insensitive():
    assert check_quote("Every row containing a missing value", EXCERPT)


def test_curly_apostrophe_matches_straight():
    assert check_quote("The student’s model achieved", EXCERPT)


def test_dash_variants_match():
    assert check_quote("0.81 precision - a strong result", EXCERPT)
    assert check_quote("0.81 precision — a strong result", EXCERPT)


def test_surrounding_punctuation_and_ellipses_stripped():
    assert check_quote('"every row containing a missing value was removed."', EXCERPT)
    assert check_quote("...explore how machine learning can be used...", EXCERPT)
    assert check_quote("…explore how machine learning…", EXCERPT)


# --- things that must NOT count as grounded ---------------------------------

def test_absent_quote():
    assert not check_quote("the model was tested on unseen data", EXCERPT)


def test_paraphrase_one_word_changed():
    assert not check_quote("every row containing a missing value was deleted", EXCERPT)


def test_stitched_quote_with_middle_ellipsis():
    assert not check_quote("The aim of this project ... for patients", EXCERPT)


def test_too_short():
    assert not check_quote("the analysis", EXCERPT)
    assert not check_quote("", EXCERPT)
    assert not check_quote("   ...  ", EXCERPT)


def test_words_must_be_contiguous():
    # both halves exist, but not next to each other
    assert not check_quote("The aim of this project was removed", EXCERPT)


# --- aggregate result --------------------------------------------------------

def test_check_quotes_counts_and_rate():
    quotes = [
        "explore how machine learning can be used",
        "every row containing a missing value was removed",
        "the model was tested on unseen data",
    ]
    result = check_quotes(quotes, EXCERPT)
    assert result.total == 3
    assert result.grounded == 2
    assert result.ungrounded == ["the model was tested on unseen data"]
    assert result.rate == pytest.approx(2 / 3)


def test_check_quotes_empty():
    result = check_quotes([], EXCERPT)
    assert (result.total, result.grounded, result.rate) == (0, 0, 0.0)


# --- real data ---------------------------------------------------------------

def test_answer_key_quotes_are_grounded():
    data = Path(__file__).resolve().parents[1] / "data"
    gt = json.loads((data / "ground_truth.json").read_text(encoding="utf-8"))["excerpts"]
    for entry in gt.values():
        text = (data / "excerpts" / entry["file"]).read_text(encoding="utf-8")
        quotes = [q for w in entry["weaknesses"] for q in w["evidence_quotes"]]
        assert check_quotes(quotes, text).rate == (1.0 if quotes else 0.0)
