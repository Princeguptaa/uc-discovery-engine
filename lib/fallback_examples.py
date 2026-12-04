"""
Saved-example fallbacks for Try It and Ask the Data, derived dynamically
from real rows in data/urbanco_labelled.csv and build_ask_stats().
"""

from typing import Any, Dict, List
import pandas as pd

from lib.compute import build_ask_stats, format_count_badge


TRYIT_FALLBACK_IDS = ["U13005", "U23492", "U30132"]


def get_tryit_fallback_examples(reviews_df: pd.DataFrame) -> List[Dict[str, Any]]:
    """Build saved Try-it examples from real verified rows in urbanco_labelled.csv."""
    subset = reviews_df[reviews_df["evidence_id"].isin(TRYIT_FALLBACK_IDS)].copy()
    by_id = {str(row["evidence_id"]): row for _, row in subset.iterrows()}

    examples: List[Dict[str, Any]] = []
    for eid in TRYIT_FALLBACK_IDS:
        row = by_id.get(eid)
        if row is None:
            continue
        examples.append(
            {
                "evidence_id": eid,
                "review_text": str(row["text"])[:500],
                "labels": {
                    "id": eid,
                    "category": str(row["category"]),
                    "repeat_signal": str(row["repeat_signal"]),
                    "main_reason": str(row["main_reason"]),
                    "service_outcome": str(row["service_outcome"]),
                    "issue_type": str(row["issue_type"]),
                    "alternative": str(row["alternative"]),
                    "need_type": str(row["need_type"]),
                    "redo_or_warranty": str(row["redo_or_warranty"]).lower() == "true",
                    "relevant": str(row["relevant"]).lower() == "true",
                    "evidence": str(row["evidence"]),
                },
            }
        )
    return examples


def get_ask_fallback_qa(reviews_df: pd.DataFrame, question: str = "") -> Dict[str, Any]:
    """
    Return saved Q&A examples grounded in build_ask_stats(reviews_df) and real Uxxxxx IDs.
    Matches the closest saved question by keyword overlap when a question is supplied.
    """
    stats = build_ask_stats(reviews_df)
    rep = stats["repeat_signal_counts"]
    reasons = stats["main_reason_counts"]
    alts = stats["alternative_counts"]
    cats = stats["category_counts"]

    will_not_n = rep.get("Will not use again", 0)
    switched_n = rep.get("Switched to a local provider or another app", 0)
    return_n = rep.get("Will use again or used again", 0)
    unclear_n = rep.get("Unclear or not about repeat use", 0)

    saved_qas = [
        {
            "question": "Why do reviewers say they will not use Urban Company again or switched?",
            "answer": (
                f"Among {format_count_badge(stats['relevant_total'])} relevant public reviews, "
                f"**{will_not_n:,}** say `Will not use again` and **{switched_n:,}** say "
                f"`Switched to a local provider or another app` (versus **{return_n:,}** returning "
                f"and **{unclear_n:,}** unclear). Across all relevant reviews, top stated reasons "
                f"include **Bad experience this time** ({format_count_badge(reasons.get('Bad experience this time', 0))}), "
                f"**Price compared with local** ({format_count_badge(reasons.get('Price compared with local', 0))}), and "
                f"**Quality not consistent** ({format_count_badge(reasons.get('Quality not consistent', 0))}) "
                f"— though `main_reason` is directional only. Reviewers describe gas-leak/extra-charge disputes "
                f"[U13005], unresolved support/refunds [U12417], and switching to local mechanics or other apps "
                f"[U23492, U01627]. Remember these counts reflect vocal Play Store reviewers, not all customers."
            ),
            "cited_ids": ["U13005", "U12417", "U23492", "U01627"],
        },
        {
            "question": "What alternatives do switching reviewers mention?",
            "answer": (
                f"Among relevant reviews ({format_count_badge(stats['relevant_total'])}), "
                f"**Local provider** is named in **{format_count_badge(alts.get('Local provider', 0))}**, "
                f"**Other app** in **{format_count_badge(alts.get('Other app', 0))}**, and "
                f"**Neighbour or family** in **{format_count_badge(alts.get('Neighbour or family', 0))}** "
                f"(while **{format_count_badge(alts.get('None', 0))}** name no alternative). "
                f"Examples include reviewers recommending local providers for trust/pricing [U09643, U23492] "
                f"or switching to other apps [U01627]."
            ),
            "cited_ids": ["U09643", "U23492", "U01627"],
        },
        {
            "question": "How do returning reviewers differ, and how common are redo/warranty complaints?",
            "answer": (
                f"Returning reviews (`Will use again or used again`, {format_count_badge(return_n)}) "
                f"often cite convenience and reliable past visits (for example [U30132, U26220]). "
                f"Meanwhile, **{format_count_badge(stats['redo_or_warranty_true'])}** relevant reviews "
                f"describe a redo or warranty follow-up (such as [U09360]), which is tracked separately "
                f"from repeat bookings. By category, `AC or appliance repair` accounts for "
                f"{format_count_badge(cats.get('AC or appliance repair', 0))} and `Home, bathroom or sofa cleaning` "
                f"accounts for {format_count_badge(cats.get('Home, bathroom or sofa cleaning', 0))}."
            ),
            "cited_ids": ["U30132", "U26220", "U09360"],
        },
    ]

    q_lower = str(question or "").lower().strip()
    if q_lower:
        q_words = set(q_lower.split())
        best = max(
            saved_qas,
            key=lambda item: len(q_words & set(item["question"].lower().split())),
        )
    else:
        best = saved_qas[0]

    return {
        "selected": best,
        "all_examples": saved_qas,
        "stats": stats,
    }

