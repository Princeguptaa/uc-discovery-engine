"""Unit tests for lib/compute.py Phase 1 functions."""

from lib.compute import (
    compute_alternatives,
    compute_bias_by_star,
    compute_bias_star_composition,
    compute_funnel,
    compute_main_reasons,
    compute_main_reasons_by_repeat,
    compute_need_type_by_category,
    compute_overview_headlines,
    compute_repeat_by_category,
    compute_repeat_by_star,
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


def test_compute_repeat_by_category_and_star():
    reviews_df = load_reviews()
    by_cat = compute_repeat_by_category(reviews_df)
    by_star = compute_repeat_by_star(reviews_df)

    assert by_cat["count"].sum() == 5349
    assert by_star["count"].sum() == 5349
    assert (by_cat[by_cat["count"] < 30]["small_sample"]).all()
    assert not (by_cat[by_cat["count"] >= 30]["small_sample"]).any()
    assert (by_star[by_star["count"] < 30]["small_sample"]).all()


def test_compute_main_reasons_and_by_repeat():
    reviews_df = load_reviews()
    reasons = compute_main_reasons(reviews_df)
    reasons_rep = compute_main_reasons_by_repeat(reviews_df)

    assert reasons["count"].sum() == 5349
    assert reasons_rep["count"].sum() == 5349
    small_reasons = reasons[reasons["count"] < 30]
    assert not small_reasons.empty
    assert (small_reasons["small_sample"]).all()


def test_compute_alternatives_marks_neighbour_small_sample():
    reviews_df = load_reviews()
    alts = compute_alternatives(reviews_df)

    assert alts["count"].sum() == 5349
    neighbour = alts[alts["alternative"] == "Neighbour or family"]
    assert len(neighbour) == 1
    assert int(neighbour.iloc[0]["count"]) < 30
    assert bool(neighbour.iloc[0]["small_sample"]) is True


def test_compute_need_type_by_category():
    reviews_df = load_reviews()
    need_cat = compute_need_type_by_category(reviews_df)

    assert need_cat["count"].sum() == 5349
    assert set(need_cat["need_type"].unique()) == {
        "Recurring and planned",
        "Episodic and reactive",
        "Unclear",
    }
    assert (need_cat[need_cat["count"] < 30]["small_sample"]).all()


