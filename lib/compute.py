"""
Runtime analytical computations for the Urban Company Repeat-Booking Discovery Engine.

All counts and percentages are derived dynamically from the loaded dataframes
and funnel_inputs.json—never hardcoded.
"""

from typing import Any, Dict, List
import pandas as pd

from lib.constants import (
    LAPSE_OR_SWITCH_SIGNALS,
    EXPLICIT_REPEAT_SIGNALS,
    RETURN_SIGNAL,
    SMALL_SAMPLE_THRESHOLD,
    UNCLEAR_REPEAT_SIGNAL,
)


def is_small_sample(n: int) -> bool:
    """Return True when sample size n is strictly below the small-sample threshold (30)."""
    return int(n) < SMALL_SAMPLE_THRESHOLD


def format_count_badge(n: int) -> str:
    """Format an n label, appending '(small sample)' whenever n < 30."""
    count = int(n)
    if is_small_sample(count):
        return f"n = {count:,} (small sample)"
    return f"n = {count:,}"


def get_relevant_df(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Return rows marked relevant == 'True'."""
    return reviews_df[reviews_df["relevant"] == "True"].copy()


def compute_funnel(
    reviews_df: pd.DataFrame, funnel_inputs: Dict[str, int]
) -> List[Dict[str, Any]]:
    """
    Compute the 4-step review funnel:
      1. Reviews pulled (from funnel_inputs.json)
      2. In labelled sample (rows in urbanco_labelled.csv)
      3. Relevant (relevant == 'True')
      4. With a repeat signal (relevant == 'True' and explicit repeat_signal)
    """
    relevant_df = get_relevant_df(reviews_df)
    explicit_df = relevant_df[
        relevant_df["repeat_signal"].isin(EXPLICIT_REPEAT_SIGNALS)
    ]

    return [
        {
            "step": "Reviews pulled",
            "count": int(funnel_inputs["pulled"]),
            "note": "Public Google Play Store reviews collected",
        },
        {
            "step": "In labelled sample",
            "count": int(len(reviews_df)),
            "note": "Stratified unflagged sample + keyword-flagged sample",
        },
        {
            "step": "Relevant",
            "count": int(len(relevant_df)),
            "note": "About a home-service booking or provider choice",
        },
        {
            "step": "With a repeat signal",
            "count": int(len(explicit_df)),
            "note": "Explicitly state returning, quitting, or switching",
        },
    ]


def compute_overview_headlines(reviews_df: pd.DataFrame) -> Dict[str, Any]:
    """Compute the three headline findings dynamically from relevant reviews."""
    relevant_df = get_relevant_df(reviews_df)
    explicit_df = relevant_df[
        relevant_df["repeat_signal"].isin(EXPLICIT_REPEAT_SIGNALS)
    ]

    lapse_df = explicit_df[
        explicit_df["repeat_signal"].isin(LAPSE_OR_SWITCH_SIGNALS)
    ]
    return_df = explicit_df[explicit_df["repeat_signal"] == RETURN_SIGNAL]

    will_not_count = int((explicit_df["repeat_signal"] == "Will not use again").sum())
    switched_count = int(
        (
            explicit_df["repeat_signal"]
            == "Switched to a local provider or another app"
        ).sum()
    )

    lapse_reasons = lapse_df[
        ~lapse_df["main_reason"].isin(["Not stated", ""])
    ]["main_reason"].value_counts()
    top_lapse_reason = str(lapse_reasons.index[0]) if len(lapse_reasons) > 0 else "Not stated"
    top_lapse_reason_n = int(lapse_reasons.iloc[0]) if len(lapse_reasons) > 0 else 0
    second_lapse_reason = str(lapse_reasons.index[1]) if len(lapse_reasons) > 1 else "Not stated"
    second_lapse_reason_n = int(lapse_reasons.iloc[1]) if len(lapse_reasons) > 1 else 0

    return_reasons = return_df[
        ~return_df["main_reason"].isin(["Not stated", ""])
    ]["main_reason"].value_counts()
    top_return_reason = str(return_reasons.index[0]) if len(return_reasons) > 0 else "Not stated"
    top_return_reason_n = int(return_reasons.iloc[0]) if len(return_reasons) > 0 else 0

    redo_count = int((relevant_df["redo_or_warranty"] == "True").sum())
    unclear_count = int(
        (relevant_df["repeat_signal"] == UNCLEAR_REPEAT_SIGNAL).sum()
    )

    return {
        "relevant_total": int(len(relevant_df)),
        "explicit_total": int(len(explicit_df)),
        "lapse_or_switch_total": int(len(lapse_df)),
        "will_not_use_again_n": will_not_count,
        "switched_n": switched_count,
        "return_total": int(len(return_df)),
        "top_lapse_reason": top_lapse_reason,
        "top_lapse_reason_n": top_lapse_reason_n,
        "second_lapse_reason": second_lapse_reason,
        "second_lapse_reason_n": second_lapse_reason_n,
        "top_return_reason": top_return_reason,
        "top_return_reason_n": top_return_reason_n,
        "redo_count": redo_count,
        "unclear_count": unclear_count,
    }


def compute_bias_star_composition(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Return counts by star rating (1-5) and flagged status across the labelled sample."""
    df = reviews_df.copy()
    df["sample_group"] = df["flagged"].apply(
        lambda v: "Keyword-flagged"
        if str(v).lower() == "true"
        else "Unflagged (stratified by star)"
    )
    grouped = (
        df.groupby(["star", "sample_group"], as_index=False)
        .size()
        .rename(columns={"size": "count"})
    )
    grouped["star"] = grouped["star"].astype(int)
    grouped["small_sample"] = grouped["count"].apply(is_small_sample)
    return grouped.sort_values(["star", "sample_group"]).reset_index(drop=True)


def compute_bias_by_star(reviews_df: pd.DataFrame, column: str) -> pd.DataFrame:
    """
    Cross-tabulate a categorical label column by star rating (1-5) on relevant reviews.
    Includes count, star_total, share_pct, and small_sample (count < 30).
    """
    relevant_df = get_relevant_df(reviews_df)
    relevant_df = relevant_df[relevant_df[column] != ""].copy()

    grouped = (
        relevant_df.groupby(["star", column], as_index=False)
        .size()
        .rename(columns={"size": "count"})
    )
    star_totals = (
        relevant_df.groupby("star", as_index=False)
        .size()
        .rename(columns={"size": "star_total"})
    )
    merged = grouped.merge(star_totals, on="star", how="left")
    merged["star"] = merged["star"].astype(int)
    merged["share_pct"] = (merged["count"] / merged["star_total"] * 100).round(1)
    merged["small_sample"] = merged["count"].apply(is_small_sample)
    return merged.sort_values(["star", "count"], ascending=[True, False]).reset_index(
        drop=True
    )


def compute_silent_non_returner_counts(reviews_df: pd.DataFrame) -> Dict[str, int]:
    """
    Compute counts of lapsing/switching vs returning vs unclear among relevant reviews.
    """
    relevant_df = get_relevant_df(reviews_df)
    will_not = int((relevant_df["repeat_signal"] == "Will not use again").sum())
    switched = int(
        (
            relevant_df["repeat_signal"]
            == "Switched to a local provider or another app"
        ).sum()
    )
    returning = int((relevant_df["repeat_signal"] == RETURN_SIGNAL).sum())
    unclear = int((relevant_df["repeat_signal"] == UNCLEAR_REPEAT_SIGNAL).sum())

    return {
        "relevant_total": int(len(relevant_df)),
        "lapse_or_switch": will_not + switched,
        "will_not_use_again": will_not,
        "switched": switched,
        "returning": returning,
        "unclear": unclear,
    }

