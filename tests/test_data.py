"""Checks on the synthetic evaluation data, so the answer key can be trusted."""

import json
import re
from pathlib import Path

import pytest

DATA = Path(__file__).resolve().parents[1] / "data"
GT = json.loads((DATA / "ground_truth.json").read_text(encoding="utf-8"))["excerpts"]

MENU = {
    "K1": "knowledge", "K2": "knowledge", "K3": "knowledge", "K4": "knowledge",
    "I1": "intellectual", "I2": "intellectual", "I3": "intellectual",
    "I4": "intellectual", "I5": "intellectual",
    "P1": "practical", "P2": "practical", "P3": "practical", "P4": "practical",
    "G1": "professional", "G2": "professional", "G3": "professional",
}


def _text(entry):
    return (DATA / "excerpts" / entry["file"]).read_text(encoding="utf-8")


@pytest.mark.parametrize("key", sorted(GT))
def test_excerpt_length(key):
    words = len(_text(GT[key]).split())
    assert 300 <= words <= 520, f"{key}: {words} words"


@pytest.mark.parametrize("key", sorted(GT))
def test_evidence_quotes_are_verbatim(key):
    text = _text(GT[key])
    for w in GT[key]["weaknesses"]:
        for q in w["evidence_quotes"]:
            assert q in text, f"{key} {w['id']}: quote not found: {q!r}"


def test_every_menu_weakness_is_planted():
    planted = {w["id"] for e in GT.values() for w in e["weaknesses"]}
    assert planted == set(MENU)


def test_criteria_match_menu():
    for key, e in GT.items():
        for w in e["weaknesses"]:
            assert w["criterion"] == MENU[w["id"]], f"{key} {w['id']}"


def test_one_control_with_no_weaknesses():
    controls = [k for k, e in GT.items() if e.get("control")]
    assert controls == ["10"] and GT["10"]["weaknesses"] == []


def test_one_to_three_weaknesses_per_non_control():
    for key, e in GT.items():
        if not e.get("control"):
            assert 1 <= len(e["weaknesses"]) <= 3, key


def test_keywords_lowercase():
    for e in GT.values():
        for w in e["weaknesses"]:
            assert all(k == k.lower() for k in w["keywords"])
            assert re.fullmatch(r"[KIPG]\d", w["id"])
