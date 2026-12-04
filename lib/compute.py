"""
Runtime analytical computations for the Urban Company Repeat-Booking Discovery Engine.

All counts and percentages are derived dynamically from the loaded dataframes
and funnel_inputs.json—never hardcoded.
"""

import re
from typing import Any, Dict, List
import pandas as pd

from lib.constants import (
    EVIDENCE_PAGE_SIZE,
    EXPLICIT_REPEAT_SIGNALS,
    LAPSE_OR_SWITCH_SIGNALS,
    RETURN_SIGNAL,
    SMALL_SAMPLE_THRESHOLD,
    UNCLEAR_REPEAT_SIGNAL,
)
from lib.privacy import is_valid_evidence_id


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


def _crosstab_relevant(
    reviews_df: pd.DataFrame,
    group_col: str,
    breakdown_col: str,
    total_col: str,
    sort_by_group_total: bool = False,
) -> pd.DataFrame:
    """Cross-tabulate breakdown_col within group_col on relevant == 'True' rows."""
    relevant_df = get_relevant_df(reviews_df)
    filtered = relevant_df[
        (relevant_df[group_col] != "") & (relevant_df[breakdown_col] != "")
    ].copy()

    grouped = (
        filtered.groupby([group_col, breakdown_col], as_index=False)
        .size()
        .rename(columns={"size": "count"})
    )
    totals = (
        filtered.groupby(group_col, as_index=False)
        .size()
        .rename(columns={"size": total_col})
    )
    merged = grouped.merge(totals, on=group_col, how="left")
    merged["share_pct"] = (merged["count"] / merged[total_col] * 100).round(1)
    merged["small_sample"] = merged["count"].apply(is_small_sample)

    if sort_by_group_total:
        return merged.sort_values(
            [total_col, group_col, "count"], ascending=[False, True, False]
        ).reset_index(drop=True)
    return merged.sort_values([group_col, "count"], ascending=[True, False]).reset_index(
        drop=True
    )


def _count_relevant_column(reviews_df: pd.DataFrame, column: str) -> pd.DataFrame:
    """Count non-empty values of a column among relevant == 'True' reviews."""
    relevant_df = get_relevant_df(reviews_df)
    filtered = relevant_df[relevant_df[column] != ""].copy()
    total = int(len(filtered))

    counts = (
        filtered.groupby(column, as_index=False)
        .size()
        .rename(columns={"size": "count"})
        .sort_values(["count", column], ascending=[False, True])
        .reset_index(drop=True)
    )
    counts["total"] = total
    counts["share_pct"] = (
        (counts["count"] / total * 100).round(1) if total > 0 else 0.0
    )
    counts["small_sample"] = counts["count"].apply(is_small_sample)
    return counts


def compute_bias_by_star(reviews_df: pd.DataFrame, column: str) -> pd.DataFrame:
    """
    Cross-tabulate a categorical label column by star rating (1-5) on relevant reviews.
    Includes count, star_total, share_pct, and small_sample (count < 30).
    """
    merged = _crosstab_relevant(reviews_df, "star", column, "star_total")
    merged["star"] = merged["star"].astype(int)
    return merged.sort_values(["star", "count"], ascending=[True, False]).reset_index(
        drop=True
    )


def compute_repeat_by_star(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Cross-tabulate repeat_signal by star rating (1-5) on relevant reviews."""
    return compute_bias_by_star(reviews_df, "repeat_signal")


def compute_repeat_by_category(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Cross-tabulate repeat_signal by category on relevant reviews."""
    return _crosstab_relevant(
        reviews_df,
        "category",
        "repeat_signal",
        "category_total",
        sort_by_group_total=True,
    )


def compute_need_type_by_category(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Cross-tabulate need_type by category on relevant reviews."""
    return _crosstab_relevant(
        reviews_df,
        "category",
        "need_type",
        "category_total",
        sort_by_group_total=True,
    )


def _map_repeat_group(signal: str) -> str:
    if signal in LAPSE_OR_SWITCH_SIGNALS:
        return "Lapsing or switching"
    if signal == RETURN_SIGNAL:
        return "Returning"
    return "Unclear / single-visit only"


def compute_main_reasons(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Compute overall main_reason counts across relevant reviews."""
    return _count_relevant_column(reviews_df, "main_reason")


def compute_main_reasons_by_repeat(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Compute main_reason counts split by repeat_signal group on relevant reviews."""
    relevant_df = get_relevant_df(reviews_df).copy()
    relevant_df["repeat_group"] = relevant_df["repeat_signal"].apply(_map_repeat_group)
    return _crosstab_relevant(
        relevant_df,
        "repeat_group",
        "main_reason",
        "group_total",
        sort_by_group_total=False,
    )


def compute_alternatives(reviews_df: pd.DataFrame) -> pd.DataFrame:
    """Compute alternative provider counts across relevant reviews."""
    return _count_relevant_column(reviews_df, "alternative")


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


def filter_evidence(
    reviews_df: pd.DataFrame,
    category: str = "All",
    star: str = "All",
    repeat_signal: str = "All",
    main_reason: str = "All",
    alternative: str = "All",
    redo_or_warranty: str = "All",
    search_query: str = "",
) -> pd.DataFrame:
    """
    Filter reviews on the 6 categorical/star filters and case-insensitive all-word AND
    search (or exact evidence_id Uxxxxx lookup).
    """
    df = reviews_df.copy()

    filter_pairs = [
        ("category", category),
        ("repeat_signal", repeat_signal),
        ("main_reason", main_reason),
        ("alternative", alternative),
        ("redo_or_warranty", redo_or_warranty),
    ]
    for col, val in filter_pairs:
        if val is not None and str(val) != "All":
            df = df[df[col].astype(str) == str(val)]

    if star is not None and str(star) != "All":
        df = df[df["star"].astype(str) == str(star)]

    query = str(search_query or "").strip()
    if query:
        if is_valid_evidence_id(query.upper()):
            df = df[df["evidence_id"].astype(str).str.upper() == query.upper()]
        else:
            tokens = [t for t in query.split() if t]
            mask = pd.Series(True, index=df.index)
            text_series = df["text"].astype(str)
            for token in tokens:
                mask &= text_series.str.contains(
                    re.escape(token), case=False, na=False, regex=True
                )
            df = df[mask]

    sort_cols = [c for c in ["date", "evidence_id"] if c in df.columns]
    if sort_cols:
        ascending = [False if c == "date" else True for c in sort_cols]
        df = df.sort_values(sort_cols, ascending=ascending, na_position="last")

    return df.reset_index(drop=True)


def paginate_evidence(
    df: pd.DataFrame,
    page: int = 1,
    page_size: int = EVIDENCE_PAGE_SIZE,
) -> Dict[str, Any]:
    """Slice a filtered reviews DataFrame to a 1-based page of size page_size (25)."""
    total = int(len(df))
    size = max(1, int(page_size))
    total_pages = max(1, (total + size - 1) // size)
    safe_page = min(max(1, int(page)), total_pages)
    start_zero = (safe_page - 1) * size
    end_zero = min(start_zero + size, total)

    return {
        "page_df": df.iloc[start_zero:end_zero].copy(),
        "total": total,
        "total_pages": total_pages,
        "page": safe_page,
        "start_row": start_zero + 1 if total > 0 else 0,
        "end_row": end_zero,
    }


def _dict_counts(series: pd.Series) -> Dict[str, int]:
    vc = series[series.astype(str) != ""].astype(str).value_counts()
    return {str(k): int(v) for k, v in vc.items()}


def _nested_crosstab_dict(df: pd.DataFrame, outer_col: str, inner_col: str) -> Dict[str, Dict[str, int]]:
    out: Dict[str, Dict[str, int]] = {}
    grouped = df.groupby([outer_col, inner_col]).size()
    for (outer_val, inner_val), cnt in grouped.items():
        o_key = str(outer_val)
        out.setdefault(o_key, {})[str(inner_val)] = int(cnt)
    return out


def build_ask_stats(reviews_df: pd.DataFrame) -> Dict[str, Any]:
    """Build the code-computed STATS block for Ask the Data from urbanco_labelled.csv."""
    relevant_df = get_relevant_df(reviews_df)
    explicit_df = relevant_df[
        relevant_df["repeat_signal"].isin(EXPLICIT_REPEAT_SIGNALS)
    ]

    return {
        "total_sampled": int(len(reviews_df)),
        "labelled_rows": int((reviews_df["category"].astype(str) != "").sum()),
        "unlabelled_dropped": int((reviews_df["category"].astype(str) == "").sum()),
        "relevant_total": int(len(relevant_df)),
        "explicit_repeat_total": int(len(explicit_df)),
        "redo_or_warranty_true": int((relevant_df["redo_or_warranty"].astype(str) == "True").sum()),
        "repeat_signal_counts": _dict_counts(relevant_df["repeat_signal"]),
        "category_counts": _dict_counts(relevant_df["category"]),
        "star_counts_sample": _dict_counts(reviews_df["star"].astype(str)),
        "star_counts_relevant": _dict_counts(relevant_df["star"].astype(str)),
        "main_reason_counts": _dict_counts(relevant_df["main_reason"]),
        "service_outcome_counts": _dict_counts(relevant_df["service_outcome"]),
        "issue_type_counts": _dict_counts(relevant_df["issue_type"]),
        "alternative_counts": _dict_counts(relevant_df["alternative"]),
        "need_type_counts": _dict_counts(relevant_df["need_type"]),
        "repeat_by_category": _nested_crosstab_dict(relevant_df, "category", "repeat_signal"),
        "repeat_by_star": _nested_crosstab_dict(
            relevant_df.assign(star_str=relevant_df["star"].astype(str)),
            "star_str",
            "repeat_signal",
        ),
        "need_type_by_category": _nested_crosstab_dict(relevant_df, "category", "need_type"),
        "small_sample_threshold": SMALL_SAMPLE_THRESHOLD,
        "scope_note": (
            "Public Play Store reviews only (not all Urban Company customers, and not "
            "the 90-day repeat-booking metric). Mark any group with n < 30 as small sample."
        ),
    }


_ASK_STOPWORDS = {
    "the", "and", "for", "with", "from", "that", "this", "what", "which", "when",
    "where", "why", "how", "are", "was", "were", "have", "has", "had", "not", "but",
    "you", "your", "they", "their", "about", "into", "over", "most", "more", "some",
    "many", "urban", "company", "customers", "customer", "reviews", "review",
}


def select_relevant_examples(
    reviews_df: pd.DataFrame, question: str, limit: int = 150
) -> List[Dict[str, Any]]:
    """
    Select up to `limit` (<= 150) relevant reviews ranked by keyword overlap with `question`.
    Each item carries its verified evidence_id (Uxxxxx) and omits confidence.
    """
    cap = min(150, max(1, int(limit)))
    relevant_df = get_relevant_df(reviews_df)
    relevant_df = relevant_df[relevant_df["category"].astype(str) != ""].copy()

    raw_tokens = re.findall(r"[a-z0-9]{2,}", str(question or "").lower())
    keywords = list(dict.fromkeys(t for t in raw_tokens if t not in _ASK_STOPWORDS))

    if keywords:
        searchable = (
            relevant_df["text"].astype(str)
            + " "
            + relevant_df["category"].astype(str)
            + " "
            + relevant_df["repeat_signal"].astype(str)
            + " "
            + relevant_df["main_reason"].astype(str)
            + " "
            + relevant_df["issue_type"].astype(str)
            + " "
            + relevant_df["alternative"].astype(str)
            + " "
            + relevant_df["need_type"].astype(str)
            + " "
            + relevant_df["evidence"].astype(str)
        ).str.lower()

        score = pd.Series(0, index=relevant_df.index, dtype="int64")
        for kw in keywords:
            score += searchable.str.contains(re.escape(kw), regex=True, na=False).astype("int64")
        relevant_df["_score"] = score
    else:
        relevant_df["_score"] = 0

    relevant_df["_explicit"] = (
        relevant_df["repeat_signal"].isin(EXPLICIT_REPEAT_SIGNALS).astype("int64")
    )
    relevant_df = relevant_df.sort_values(
        ["_score", "_explicit", "evidence_id"],
        ascending=[False, False, True],
    ).head(cap)

    examples: List[Dict[str, Any]] = []
    for _, row in relevant_df.iterrows():
        examples.append(
            {
                "evidence_id": str(row["evidence_id"]),
                "star": int(row["star"]) if pd.notna(row["star"]) else None,
                "category": str(row["category"]),
                "repeat_signal": str(row["repeat_signal"]),
                "main_reason": str(row["main_reason"]),
                "service_outcome": str(row["service_outcome"]),
                "issue_type": str(row["issue_type"]),
                "alternative": str(row["alternative"]),
                "need_type": str(row["need_type"]),
                "redo_or_warranty": str(row["redo_or_warranty"]),
                "evidence": str(row["evidence"]),
                "text": str(row["text"])[:300],
            }
        )
    return examples

