"""Privacy, XSS-escaping, citation validation, and static-hygiene tests."""

from pathlib import Path
import pandas as pd

from lib.privacy import (
    highlight_evidence,
    highlight_search_terms,
    is_valid_evidence_id,
    sanitize_export,
    strip_invalid_citations,
)

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_highlight_evidence_escapes_html_and_xss():
    raw = '<script>alert("xss")</script> Great service will book again'
    out = highlight_evidence(raw, "will book again")
    assert "<script>" not in out
    assert "&lt;script&gt;" in out
    assert "<mark>will book again</mark>" in out


def test_highlight_search_terms_escapes_query_and_text():
    raw = "<b>Technician</b> was late & charged extra"
    out = highlight_search_terms(raw, "<b>Technician</b> extra")
    assert "<b>" not in out
    assert "&lt;b&gt;" in out
    assert "<mark>extra</mark>" in out


def test_highlight_search_terms_does_not_corrupt_html_entities():
    raw = '<script>alert("xss")</script> Technician was late'
    out = highlight_search_terms(raw, "lt late")
    assert "<script>" not in out
    assert "&lt;script&gt;" in out
    assert "&<mark>lt</mark>;" not in out
    assert "<mark>late</mark>" in out


def test_sanitize_export_drops_confidence():
    df = pd.DataFrame(
        [
            {"evidence_id": "U00001", "category": "Salon or beauty", "confidence": "High"},
            {"evidence_id": "U00002", "category": "Other or unclear", "Confidence": "Low"},
        ]
    )
    cleaned = sanitize_export(df)
    assert "confidence" not in [c.lower() for c in cleaned.columns]
    assert list(cleaned.columns) == ["evidence_id", "category"]


def test_evidence_export_columns_omit_confidence_and_play_store_ids():
    from lib.data_loader import load_reviews
    from views.evidence import EXPORT_COLUMNS

    df = load_reviews().head(5)
    cleaned = sanitize_export(df[[c for c in EXPORT_COLUMNS if c in df.columns]].copy())
    lower_cols = [c.lower() for c in cleaned.columns]
    assert "evidence_id" in lower_cols
    assert "confidence" not in lower_cols
    assert "reviewid" not in lower_cols
    assert "username" not in lower_cols
    assert cleaned["evidence_id"].apply(is_valid_evidence_id).all()


def test_strip_invalid_citations():
    text = "Customers cite delays [U00001, U99999] and pricing [U88888]."
    cleaned = strip_invalid_citations(text, {"U00001"})
    assert "U00001" in cleaned
    assert "U99999" not in cleaned
    assert "U88888" not in cleaned


def test_is_valid_evidence_id():
    assert is_valid_evidence_id("U00001")
    assert is_valid_evidence_id("U12345")
    assert not is_valid_evidence_id("E0001")
    assert not is_valid_evidence_id("gp:12345")


def test_no_personal_names_or_second_labeller_in_app_files():
    app_files = (
        [ROOT_DIR / "app.py", ROOT_DIR / "README.md"]
        + list((ROOT_DIR / "lib").glob("*.py"))
        + list((ROOT_DIR / "views").glob("*.py"))
        + list((ROOT_DIR / ".streamlit").glob("*.toml"))
    )
    forbidden_terms = ["prince", "gupta", "second-labeller", "second labeller"]
    for path in app_files:
        content = path.read_text(encoding="utf-8").lower()
        for term in forbidden_terms:
            assert term not in content, f"Forbidden term {term!r} found in {path}"


def test_no_confidence_shown_in_app_or_views():
    ui_files = [ROOT_DIR / "app.py"] + list((ROOT_DIR / "views").glob("*.py"))
    for path in ui_files:
        content = path.read_text(encoding="utf-8").lower()
        assert "confidence" not in content, f"'confidence' found in UI file {path}"

