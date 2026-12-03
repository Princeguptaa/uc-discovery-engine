"""Unit tests for lib/compute.py Phase 1 functions."""

from lib.compute import (
    compute_bias_by_star,
    compute_bias_star_composition,
    compute_funnel,
    compute_overview_headlines,
    compute_silent_non_returner_counts,
    format_count_badge,
    is_small_sample,
)
from lib.data_loader import load_funnel_inputs, load_reviews


def test_small_sample_helpers():
    assert is_small_sample(29) is True
    assert is_small_sample(30) is False
    assert format_count_badge(12) == "n = 12 (small sample)"
    assert format_count_badge(30) == "n = 30"


def test_compute_funnel_matches_funnel_inputs():
    reviews_df = load_reviews()
    funnel_inputs = load_funnel_inputs()
    steps = compute_funnel(reviews_df, funnel_inputs)

    counts = {s["step"]: s["count"] for s in steps}
    assert counts["Reviews pulled"] == funnel_inputs["pulled"] == 88239
    assert counts["In labelled sample"] == funnel_inputs["in_labelled_sample"] == 6000
    assert counts["Relevant"] == funnel_inputs["relevant"] == 5349
    assert counts["With a repeat signal"] == funnel_inputs["with_repeat_signal"] == 2140


def test_compute_overview_headlines_totals():
    reviews_df = load_reviews()
    h = compute_overview_headlines(reviews_df)

    assert h["relevant_total"] == 5349
    assert h["explicit_total"] == 2140
    assert h["lapse_or_switch_total"] + h["return_total"] == h["explicit_total"]
    assert h["will_not_use_again_n"] + h["switched_n"] == h["lapse_or_switch_total"]
    assert h["explicit_total"] + h["unclear_count"] == h["relevant_total"]
    assert h["top_lapse_reason"] != "Not stated"
    assert h["top_return_reason"] != "Not stated"
    assert h["redo_count"] > 0


def test_compute_bias_star_composition_stratified_unflagged():
    reviews_df = load_reviews()
    comp = compute_bias_star_composition(reviews_df)
    unflagged = comp[comp["sample_group"] == "Unflagged (stratified by star)"]
    assert list(unflagged["star"]) == [1, 2, 3, 4, 5]
    assert (unflagged["count"] == 400).all()
    assert comp["count"].sum() == 6000


def test_compute_bias_by_star_sums_and_small_sample_flag():
    reviews_df = load_reviews()
    rep = compute_bias_by_star(reviews_df, "repeat_signal")
    assert rep["count"].sum() == 5349
    assert (rep[rep["count"] < 30]["small_sample"]).all()
    assert not (rep[rep["count"] >= 30]["small_sample"]).any()


def test_compute_silent_non_returner_counts():
    reviews_df = load_reviews()
    s = compute_silent_non_returner_counts(reviews_df)
    assert s["relevant_total"] == 5349
    assert s["lapse_or_switch"] == s["will_not_use_again"] + s["switched"]
    assert s["lapse_or_switch"] + s["returning"] + s["unclear"] == s["relevant_total"]

