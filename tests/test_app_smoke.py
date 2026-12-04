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
