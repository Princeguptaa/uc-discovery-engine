"""Tests for lib/quality.py and dynamic metrics on views/method.py."""

from pathlib import Path

from lib.data_loader import (
    load_funnel_inputs,
    load_golden,
    load_holdout,
    load_prompt_comparison,
    load_reviews,
)
from lib.quality import (
    compute_golden_metrics,
    compute_holdout_metrics,
    compute_pipeline_counts,
    evaluate_ai_gate,
    format_prompt_comparison,
)

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_pipeline_counts_match_data():
    counts = compute_pipeline_counts(load_reviews(), load_funnel_inputs())
    assert counts["pulled"] == 88239
    assert counts["in_labelled_sample"] == 6000
    assert counts["labelled_rows"] == 5839
    assert counts["unlabelled_dropped"] == 161
    assert counts["labelled_rows"] + counts["unlabelled_dropped"] == counts["in_labelled_sample"]
    assert counts["relevant"] == 5349
    assert counts["with_repeat_signal"] == 2140


def test_golden_metrics_computed_from_csv():
    golden = compute_golden_metrics(load_golden())
    assert golden["n"] == 30
    by_field = {row["field"]: row for row in golden["fields"]}
    assert by_field["category"]["denominator"] == "28/30"
    assert by_field["repeat_signal"]["denominator"] == "24/30"
    assert by_field["main_reason"]["denominator"] == "15/30"


def test_holdout_metrics_and_macro_f1_match_csv_and_json():
    holdout = compute_holdout_metrics(load_holdout())
    prompt_comp = load_prompt_comparison()
    v2 = next(r for r in prompt_comp if r["set"] == "holdout_v2")

    assert holdout["n"] == 100
    by_field = {row["field"]: row for row in holdout["fields"]}
    assert by_field["category"]["denominator"] == "92/100"
    assert by_field["repeat_signal"]["denominator"] == "85/100"
    assert by_field["main_reason"]["denominator"] == "69/100"
    assert holdout["keyword_baseline"]["denominator"] == "86/100"

    assert holdout["ai_macro_f1_3dp"] == v2["macro_f1"] == 0.589
    assert holdout["kw_macro_f1_3dp"] == v2["keyword_macro_f1"] == 0.469


def test_evaluate_ai_gate_on_and_off_branches():
    holdout_df = load_holdout()
    gate = evaluate_ai_gate(holdout_df)
    assert gate["is_on"] is True
    assert gate["status"] == "ON"

    # If AI fails threshold (< 0.75) or trails keyword Macro-F1, gate turns OFF
    failing_df = holdout_df.copy()
    failing_df["repeat_signal"] = "Unclear or not about repeat use"
    gate_off = evaluate_ai_gate(failing_df)
    assert gate_off["is_on"] is False
    assert gate_off["status"] == "OFF"


def test_format_prompt_comparison():
    df = format_prompt_comparison(load_prompt_comparison())
    assert len(df) == 7
    assert "AI Macro-F1" in df.columns


def test_method_view_has_no_hardcoded_metrics():
    method_source = (ROOT_DIR / "views" / "method.py").read_text(encoding="utf-8")
    forbidden_literals = [
        "93.3",
        "80.0",
        "50.0",
        "92.0",
        "85.0",
        "69.0",
        "0.589",
        "0.469",
        "88,239",
        "88239",
        "5,839",
        "5839",
        "5,349",
        "5349",
        "2,140",
        "2140",
        "161",
    ]
    for literal in forbidden_literals:
        assert literal not in method_source, f"Hardcoded metric {literal!r} found in views/method.py"

