"""Try It screen: live <=500 char review labeller with Prompt C, borderline gate, and fallback."""

import html
import pandas as pd
import streamlit as st

from lib.ai_client import get_ai_status, run_tryit_labelling
from lib.data_loader import load_holdout, load_reviews
from lib.fallback_examples import get_tryit_fallback_examples
from lib.labeller import MAX_TRYIT_CHARS
from lib.privacy import highlight_evidence


def _render_label_result(review_text: str, labels: dict, quality: dict | None = None) -> None:
    """Render structured AI labels and XSS-safely highlighted evidence phrase."""
    if quality is not None:
        if quality.get("is_borderline"):
            st.warning(f"**Quality check:** {quality['status']}")
        else:
            st.success(f"**Quality check:** {quality['status']}")

    highlighted = highlight_evidence(review_text, labels.get("evidence", ""))
    st.markdown(
        "<div style='border: 1px solid #CBD5E1; border-radius: 8px; padding: 12px 14px; "
        "background: #FFFFFF; font-size: 14px; line-height: 1.5; margin-bottom: 12px; "
        "word-break: break-word; overflow-wrap: anywhere;'>"
        f"<strong>Highlighted evidence:</strong><br>{highlighted}"
        "</div>",
        unsafe_allow_html=True,
    )

    rows = [
        {"Field": "category", "Label": str(labels.get("category", ""))},
        {"Field": "repeat_signal", "Label": str(labels.get("repeat_signal", ""))},
        {"Field": "main_reason", "Label": str(labels.get("main_reason", ""))},
        {"Field": "service_outcome", "Label": str(labels.get("service_outcome", ""))},
        {"Field": "issue_type", "Label": str(labels.get("issue_type", ""))},
        {"Field": "alternative", "Label": str(labels.get("alternative", ""))},
        {"Field": "need_type", "Label": str(labels.get("need_type", ""))},
        {"Field": "redo_or_warranty", "Label": str(labels.get("redo_or_warranty", ""))},
        {"Field": "relevant", "Label": str(labels.get("relevant", ""))},
        {"Field": "evidence", "Label": str(labels.get("evidence", ""))},
    ]
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)


def render_tryit() -> None:
    """Render Screen 7: Try It."""
    st.title("Try It")
    st.write(
        "Paste a single Urban Company Play Store review (up to 500 characters) to see how "
        "Prompt C labels repeat intent, reasons, alternatives, and evidence live."
    )

    reviews_df = load_reviews()
    holdout_df = load_holdout()
    status = get_ai_status(holdout_df)

    st.caption(
        f"AI Gate: **{status['gate']['status']}** · "
        f"Session quota: **{status['session_used']}/{status['session_cap']}** · "
        f"Daily UTC quota: **{status['daily_used']}/{status['daily_cap']}**"
    )

    st.warning("Do not enter personal or account details. Pasted text is not stored.")

    review_text = st.text_area(
        "Paste a review to label (max 500 characters)",
        max_chars=MAX_TRYIT_CHARS,
        height=130,
        key="tryit_input",
        placeholder="Example: Booked AC service twice, technician came on time and fixed cooling. Will book again.",
    )

    submitted = st.button("Label review", type="primary")
    fallback_examples = get_tryit_fallback_examples(reviews_df)

    if submitted:
        if not review_text.strip():
            st.info("Please paste a review first.")
        else:
            res = run_tryit_labelling(review_text, holdout_df)
            if res["ok"]:
                st.caption(f"Live result from `{html.escape(str(res['model_used']))}`")
                _render_label_result(
                    review_text[:MAX_TRYIT_CHARS],
                    res["data"],
                    quality=res.get("quality"),
                )
            elif res["mode"] == "malformed":
                st.warning(res["message"])
            else:
                st.info(res["message"])
                st.subheader("Saved verified examples (fallback)")
                for ex in fallback_examples:
                    st.markdown(f"**Example `{ex['evidence_id']}`**")
                    _render_label_result(ex["review_text"], ex["labels"])
    elif not status["live_enabled"]:
        st.info(
            "Live AI is currently in saved-example fallback mode "
            f"({status['reason'].replace('_', ' ')}). Below are real verified rows from the dataset."
        )
        for ex in fallback_examples:
            st.markdown(f"**Example `{ex['evidence_id']}`**")
            _render_label_result(ex["review_text"], ex["labels"])
