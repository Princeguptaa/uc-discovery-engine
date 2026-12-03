"""Data integrity and schema validation tests."""

from pathlib import Path
import pandas as pd

from lib.constants import EXPLICIT_REPEAT_SIGNALS
from lib.data_loader import (
    DATA_DIR,
    load_funnel_inputs,
    load_golden,
    load_holdout,
    load_prompt_comparison,
    load_reviews,
)
from lib.privacy import is_valid_evidence_id

ROOT_DIR = Path(__file__).resolve().parent.parent


def test_data_files_live_only_in_data_dir():
    expected = [
        "urbanco_labelled.csv",
        "golden_results.csv",
        "holdout_results.csv",
        "prompt_comparison.json",
        "funnel_inputs.json",
    ]
    for name in expected:
        assert (DATA_DIR / name).exists(), f"Missing {name} in data/"
        assert not (ROOT_DIR / name).exists(), f"Duplicate {name} in repo root"


def test_keep_default_na_false_preserves_none_strings():
    reviews_df = load_reviews()
    assert not reviews_df["issue_type"].isna().any()
    assert not reviews_df["alternative"].isna().any()
    assert (reviews_df["issue_type"] == "None").sum() > 0
    assert (reviews_df["alternative"] == "None").sum() > 0


def test_funnel_totals_match_data():
    reviews_df = load_reviews()
    funnel = load_funnel_inputs()

    assert funnel["pulled"] == 88239
    assert len(reviews_df) == funnel["in_labelled_sample"] == 6000

    relevant_df = reviews_df[reviews_df["relevant"] == "True"]
    assert len(relevant_df) == funnel["relevant"] == 5349

    with_repeat = relevant_df[relevant_df["repeat_signal"].isin(EXPLICIT_REPEAT_SIGNALS)]
    assert len(with_repeat) == funnel["with_repeat_signal"] == 2140


def test_evidence_ids_valid_and_unique():
    reviews_df = load_reviews()
    assert reviews_df["evidence_id"].apply(is_valid_evidence_id).all()
    assert reviews_df["evidence_id"].is_unique


def test_golden_holdout_and_prompt_comparison_shapes():
    golden_df = load_golden()
    holdout_df = load_holdout()
    prompt_comp = load_prompt_comparison()

    assert len(golden_df) == 30
    assert len(holdout_df) == 100
    assert holdout_df["star"].astype(int).value_counts().to_dict() == {
        1: 20,
        2: 20,
        3: 20,
        4: 20,
        5: 20,
    }
    assert len(prompt_comp) == 7

