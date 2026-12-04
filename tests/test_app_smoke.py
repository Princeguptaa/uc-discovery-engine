"""Streamlit AppTest smoke tests across application views."""

from pathlib import Path
from streamlit.testing.v1 import AppTest

from lib.constants import FOOTER_TEXT, NAV_VIEWS

APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")


def test_app_renders_all_routes_without_exception():
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    assert not at.exception

    for view_name in NAV_VIEWS:
        at.sidebar.radio[0].set_value(view_name).run()
        assert not at.exception, f"Exception on route {view_name}: {at.exception}"
        markdown_text = "\n".join(m.value for m in at.markdown)
        assert FOOTER_TEXT in markdown_text, f"Footer missing on route {view_name}"


def test_return_vs_lapse_smoke_notes_and_small_sample():
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    at.sidebar.radio[0].set_value("Return vs Lapse").run()
    assert not at.exception

    warnings = "\n".join(w.value for w in at.warning)
    assert "directional only" in warnings.lower()
    assert "50% golden" in warnings.lower()
    assert "69% holdout" in warnings.lower()

    captions = "\n".join(c.value for c in at.caption)
    assert "small sample" in captions.lower()


def test_categories_smoke():
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    at.sidebar.radio[0].set_value("Categories").run()
    assert not at.exception

    captions = "\n".join(c.value for c in at.caption)
    assert "n = 5,349" in captions


def test_evidence_browser_smoke_filters_search_and_pagination():
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    at.sidebar.radio[0].set_value("Evidence Browser").run()
    assert not at.exception

    assert len(at.selectbox) == 6
    assert len(at.text_input) == 1
    assert "Showing 1–25 of 6,000 matching reviews" in "\n".join(c.value for c in at.caption)

    # Next page
    next_btn = [b for b in at.button if b.label == "Next"][0]
    next_btn.click().run()
    assert not at.exception
    assert "Showing 26–50 of 6,000 matching reviews" in "\n".join(c.value for c in at.caption)

    # All-word search resets to page 1 and highlights <mark>
    at.text_input[0].set_value("ac gas").run()
    assert not at.exception
    assert "Page <strong>1</strong>" in "\n".join(m.value for m in at.markdown)
    assert "<mark>" in "\n".join(m.value for m in at.markdown)

    # Filter to small sample group
    at.text_input[0].set_value("").run()
    at.selectbox[4].set_value("Neighbour or family").run()
    assert not at.exception
    assert "small sample" in "\n".join(c.value for c in at.caption).lower()


def test_method_and_quality_smoke():
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()
    at.sidebar.radio[0].set_value("Method and Quality").run()
    assert not at.exception

    successes = "\n".join(s.value for s in at.success)
    assert "AI Gate Status: ON" in successes
    assert "85.0%" in successes
    assert "0.589" in successes
    assert "0.469" in successes

    captions = "\n".join(c.value for c in at.caption)
    assert "161" in captions
    assert "api drops" in captions.lower()


def test_tryit_and_ask_fallback_smoke():
    at = AppTest.from_file(APP_PATH, default_timeout=30)
    at.run()

    # Try It page
    at.sidebar.radio[0].set_value("Try It").run()
    assert not at.exception
    warnings = "\n".join(w.value for w in at.warning)
    assert "do not enter personal or account details" in warnings.lower()
    assert len(at.text_area) == 1
    assert at.text_area[0].max_chars == 500
    at.text_area[0].set_value("Great AC service. Will book again.").run()
    at.button[0].click().run()
    assert not at.exception

    # Ask the Data page
    at.sidebar.radio[0].set_value("Ask the Data").run()
    assert not at.exception
    assert len(at.text_input) == 1
    # Click first suggested question button
    at.button[0].click().run()
    assert not at.exception
    assert len(at.markdown) > 0



