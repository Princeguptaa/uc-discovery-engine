"""
Dynamic quality evaluation, agreement metrics, Macro-F1, and AI Gate logic.

All metrics are computed at runtime from golden_results.csv, holdout_results.csv,
urbanco_labelled.csv, funnel_inputs.json, and prompt_comparison.json.
"""

from typing import Any, Dict, Iterable, List, Sequence
import pandas as pd

from lib.constants import (
    AI_GATE_MIN_AGREEMENT,
    EXPLICIT_REPEAT_SIGNALS,
    REPEAT_SIGNALS,
)


def compute_pipeline_counts(
    reviews_df: pd.DataFrame, funnel_inputs: Dict[str, int]
) -> Dict[str, int]:
    """Compute pipeline stage counts and API-drop unlabelled count from runtime data."""
    labelled_mask = reviews_df["category"].astype(str) != ""
    relevant_mask = reviews_df["relevant"].astype(str) == "True"
    explicit_mask = relevant_mask & reviews_df["repeat_signal"].isin(
        EXPLICIT_REPEAT_SIGNALS
    )
    return {
        "pulled": int(funnel_inputs["pulled"]),
        "in_labelled_sample": int(len(reviews_df)),
        "labelled_rows": int(labelled_mask.sum()),
        "unlabelled_dropped": int((~labelled_mask).sum()),
        "relevant": int(relevant_mask.sum()),
        "with_repeat_signal": int(explicit_mask.sum()),
    }


def _agreement_row(
    df: pd.DataFrame, field_label: str, truth_col: str, pred_col: str
) -> Dict[str, Any]:
    total = int(len(df))
    matched = int((df[truth_col].astype(str) == df[pred_col].astype(str)).sum())
    agreement = (matched / total) if total > 0 else 0.0
    return {
        "field": field_label,
        "matched": matched,
        "total": total,
        "denominator": f"{matched}/{total}",
        "agreement": agreement,
        "agreement_pct": round(agreement * 100, 1),
    }


def compute_golden_metrics(golden_df: pd.DataFrame) -> Dict[str, Any]:
    """Compute agreement metrics with denominators on the researcher-labelled golden set."""
    rows = [
        _agreement_row(golden_df, "category", "h_category", "category"),
        _agreement_row(golden_df, "repeat_signal", "h_repeat", "repeat_signal"),
        _agreement_row(golden_df, "main_reason", "h_reason", "main_reason"),
    ]
    return {"n": int(len(golden_df)), "fields": rows}


def compute_macro_f1(
    y_true: Iterable[str],
    y_pred: Iterable[str],
    classes: Sequence[str] = REPEAT_SIGNALS,
) -> Dict[str, Any]:
    """Compute unweighted multi-class Macro-F1 and per-class F1 scores."""
    true_s = pd.Series(list(y_true), dtype="object").astype(str)
    pred_s = pd.Series(list(y_pred), dtype="object").astype(str)

    per_class: List[Dict[str, Any]] = []
    for cls in classes:
        tp = int(((true_s == cls) & (pred_s == cls)).sum())
        fp = int(((true_s != cls) & (pred_s == cls)).sum())
        fn = int(((true_s == cls) & (pred_s != cls)).sum())
        support = int((true_s == cls).sum())
        pred_count = int((pred_s == cls).sum())
        denom = 2 * tp + fp + fn
        f1 = (2 * tp / denom) if denom > 0 else 0.0
        precision = (tp / (tp + fp)) if (tp + fp) > 0 else 0.0
        recall = (tp / (tp + fn)) if (tp + fn) > 0 else 0.0
        per_class.append(
            {
                "class": cls,
                "support": support,
                "predicted": pred_count,
                "tp": tp,
                "precision": round(precision, 3),
                "recall": round(recall, 3),
                "f1": round(f1, 3),
                "_raw_f1": f1,
            }
        )

    macro_f1 = (
        sum(row["_raw_f1"] for row in per_class) / len(per_class) if per_class else 0.0
    )
    for row in per_class:
        row.pop("_raw_f1", None)

    return {
        "macro_f1": round(macro_f1, 4),
        "macro_f1_3dp": round(macro_f1, 3),
        "per_class": per_class,
    }


def compute_holdout_metrics(holdout_df: pd.DataFrame) -> Dict[str, Any]:
    """Compute held-out audit agreement, keyword baseline raw accuracy, and Macro-F1."""
    fields = [
        _agreement_row(holdout_df, "category", "audit_category", "category"),
        _agreement_row(holdout_df, "repeat_signal", "audit_repeat", "repeat_signal"),
        _agreement_row(holdout_df, "main_reason", "audit_reason", "main_reason"),
    ]
    kw_row = _agreement_row(
        holdout_df, "repeat_signal (keyword baseline)", "audit_repeat", "kw_repeat"
    )
    ai_f1 = compute_macro_f1(holdout_df["audit_repeat"], holdout_df["repeat_signal"])
    kw_f1 = compute_macro_f1(holdout_df["audit_repeat"], holdout_df["kw_repeat"])

    return {
        "n": int(len(holdout_df)),
        "fields": fields,
        "keyword_baseline": kw_row,
        "ai_macro_f1": ai_f1["macro_f1"],
        "ai_macro_f1_3dp": ai_f1["macro_f1_3dp"],
        "kw_macro_f1": kw_f1["macro_f1"],
        "kw_macro_f1_3dp": kw_f1["macro_f1_3dp"],
        "ai_per_class": ai_f1["per_class"],
        "kw_per_class": kw_f1["per_class"],
    }


def evaluate_ai_gate(holdout_df: pd.DataFrame) -> Dict[str, Any]:
    """
    Evaluate Spec §6 AI Gate:
      AI features are ON iff held-out repeat_signal agreement >= 0.75
      AND AI Macro-F1 > keyword baseline Macro-F1.
    """
    metrics = compute_holdout_metrics(holdout_df)
    repeat_row = next(
        row for row in metrics["fields"] if row["field"] == "repeat_signal"
    )
    repeat_agreement = float(repeat_row["agreement"])
    ai_macro_f1 = float(metrics["ai_macro_f1"])
    kw_macro_f1 = float(metrics["kw_macro_f1"])

    is_on = (repeat_agreement >= AI_GATE_MIN_AGREEMENT) and (ai_macro_f1 > kw_macro_f1)
    return {
        "is_on": bool(is_on),
        "status": "ON" if is_on else "OFF",
        "repeat_agreement": repeat_agreement,
        "repeat_agreement_pct": repeat_row["agreement_pct"],
        "repeat_matched": int(repeat_row["matched"]),
        "repeat_total": int(repeat_row["total"]),
        "repeat_denominator": repeat_row["denominator"],
        "min_agreement": AI_GATE_MIN_AGREEMENT,
        "ai_macro_f1": ai_macro_f1,
        "ai_macro_f1_3dp": metrics["ai_macro_f1_3dp"],
        "kw_macro_f1": kw_macro_f1,
        "kw_macro_f1_3dp": metrics["kw_macro_f1_3dp"],
        "kw_raw_agreement": float(metrics["keyword_baseline"]["agreement"]),
        "kw_raw_pct": float(metrics["keyword_baseline"]["agreement_pct"]),
        "kw_denominator": metrics["keyword_baseline"]["denominator"],
    }


def format_prompt_comparison(prompt_comp: List[Dict[str, Any]]) -> pd.DataFrame:
    """Format prompt_comparison.json records into a clean table."""
    rows = []
    for item in prompt_comp:
        rows.append(
            {
                "Set": item.get("set", ""),
                "Prompt": item.get("prompt", ""),
                "Model": item.get("model", ""),
                "n": int(item.get("n", 0)),
                "Category (%)": item.get("category"),
                "Repeat (%)": item.get("repeat"),
                "Reason (%)": item.get("reason"),
                "AI Macro-F1": (
                    f"{item['macro_f1']:.3f}" if "macro_f1" in item else "—"
                ),
                "Keyword Macro-F1": (
                    f"{item['keyword_macro_f1']:.3f}"
                    if "keyword_macro_f1" in item
                    else "—"
                ),
            }
        )
    return pd.DataFrame(rows)

