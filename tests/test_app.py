"""Headless click-through of the Streamlit app in demo (cached) mode.

Uses the saved responses for excerpt 01 in data/cache/gemini/.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")
CACHE = Path(__file__).resolve().parents[1] / "data" / "cache" / "gemini"
CRITERIA = ["knowledge", "intellectual", "practical", "professional"]


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("ALLOW_LIVE", "0")
    monkeypatch.setenv("CACHE_SOURCE", "gemini")
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    assert not at.exception
    return at


def test_loads_in_demo_mode_with_only_cached_provider(app):
    assert app.title[0].value == "Rubric Feedback Companion"
    assert len(app.sidebar.selectbox) == 0  # no model choice in the public demo
    assert any("saved responses" in m.value for m in app.sidebar.markdown)
    assert any("Draft feedback" in i.value for i in app.info)


@pytest.mark.skipif(not CACHE.exists() or not any(CACHE.glob("*.json")), reason="no cached responses")
def test_marker_flow_draft_accept_export_and_coach(app):
    key = "01:cached"
    app.button(key=f"draft_{key}").click().run()
    assert not app.exception
    subheaders = [s.value for s in app.subheader]
    assert "Intellectual Skills" in subheaders
    assert not app.error, [e.value for e in app.error]

    # the AI only suggests: marker band and mark start unset
    assert app.selectbox(key=f"band_{key}_intellectual").value == "— choose —"
    assert app.selectbox(key=f"mark_{key}").value == "— choose —"

    for cid in CRITERIA:
        app.checkbox(key=f"accept_{key}_{cid}").check()
    app.selectbox(key=f"band_{key}_intellectual").set_value("C")
    app.selectbox(key=f"mark_{key}").set_value(55)
    app.run()
    assert any("4/4 criteria accepted" in c.value for c in app.caption)

    app.button(key=f"coach_{key}").click().run()
    assert not app.exception
    headers = [s.value for s in app.subheader]
    assert "Your priorities" in headers and "Questions for your supervisor" in headers
    assert not app.warning or all("not found" in w.value for w in app.warning)


@pytest.mark.skipif(not CACHE.exists() or not any(CACHE.glob("*.json")), reason="no cached responses")
def test_coach_shows_the_feedback_it_uses(app):
    key = "01:cached"
    app.button(key=f"draft_{key}").click().run()
    app.checkbox(key=f"accept_{key}_intellectual").check().run()
    assert any("1 criterion." in c.value for c in app.caption)
    assert any(e.label == "Feedback this plan is based on" for e in app.expander)
    assert any("Improvements:" in t.value for t in app.text)


@pytest.mark.skipif(not CACHE.exists() or not any(CACHE.glob("*.json")), reason="no cached responses")
def test_coach_works_with_one_criterion_accepted(app):
    key = "01:cached"
    app.button(key=f"draft_{key}").click().run()
    app.checkbox(key=f"accept_{key}_knowledge").check().run()
    app.button(key=f"coach_{key}").click().run()
    assert "Your priorities" in [s.value for s in app.subheader]
    assert not app.warning


@pytest.mark.skipif(not CACHE.exists() or not any(CACHE.glob("*.json")), reason="no cached responses")
def test_coach_falls_back_to_drafts_when_edited_in_demo(app):
    key = "01:cached"
    app.button(key=f"draft_{key}").click().run()
    box = app.text_area(key=f"text_{key}_knowledge")
    box.set_value(box.value + "\n- Marker's own extra note.")
    app.checkbox(key=f"accept_{key}_knowledge").check().run()
    app.button(key=f"coach_{key}").click().run()
    assert "Your priorities" in [s.value for s in app.subheader]
    assert any("original drafts" in i.value for i in app.info)
