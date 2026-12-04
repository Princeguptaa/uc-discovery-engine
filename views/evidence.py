"""Evidence browser screen: 6 filters, all-word search, 25/page pagination, and CSV export."""

import html
import streamlit as st

from lib.compute import filter_evidence, format_count_badge, paginate_evidence
from lib.constants import (
    ALTERNATIVES,
    CATEGORIES,
    EVIDENCE_PAGE_SIZE,
    MAIN_REASONS,
    PALETTE,
    REPEAT_SIGNALS,
)
from lib.data_loader import load_reviews
from lib.privacy import highlight_search_terms, sanitize_export

EXPORT_COLUMNS = [
    "evidence_id",
    "date",
    "star",
    "category",
    "repeat_signal",
    "main_reason",
    "service_outcome",
    "issue_type",
    "alternative",
    "need_type",
    "redo_or_warranty",
    "relevant",
    "evidence",
    "text",
]


def _prev_page() -> None:
    st.session_state["evidence_page"] = max(
        1, int(st.session_state.get("evidence_page", 1)) - 1
    )


def _next_page(total_pages: int) -> None:
    st.session_state["evidence_page"] = min(
        total_pages, int(st.session_state.get("evidence_page", 1)) + 1
    )


def _format_card_html(row, search_query: str) -> str:
    """Render a single XSS-safe review card with escaped metadata and highlighted text."""
    eid = html.escape(str(row.get("evidence_id", "")))
    star_val = html.escape(str(row.get("star", "")))
    date_val = row.get("date")
    if hasattr(date_val, "strftime") and str(date_val) != "NaT":
        date_str = date_val.strftime("%Y-%m")
    else:
        date_str = html.escape(str(date_val)[:7] if date_val else "Unknown")

    category = html.escape(str(row.get("category") or "Unlabelled"))
    repeat_signal = html.escape(str(row.get("repeat_signal") or "Unlabelled"))
    main_reason = html.escape(str(row.get("main_reason") or "Unlabelled"))
    service_outcome = html.escape(str(row.get("service_outcome") or "Unlabelled"))
    issue_type = html.escape(str(row.get("issue_type") or "None"))
    alternative = html.escape(str(row.get("alternative") or "None"))
    need_type = html.escape(str(row.get("need_type") or "Unlabelled"))
    redo = html.escape(str(row.get("redo_or_warranty") or "False"))

    highlighted_body = highlight_search_terms(
        str(row.get("text", "")),
        search_query,
        fallback_phrase=str(row.get("evidence", "")),
    )

    return (
        "<div style='border: 1px solid #CBD5E1; border-radius: 8px; padding: 12px 14px; "
        "margin-bottom: 12px; background-color: #FFFFFF; font-size: 14px; line-height: 1.5; "
        "word-break: break-word; overflow-wrap: anywhere;'>"
        f"<div style='display: flex; flex-wrap: wrap; justify-content: space-between; gap: 8px; "
        f"margin-bottom: 6px; font-weight: 600; color: {PALETTE['blue']};'>"
        f"<span>{eid} &bull; {star_val}&#9733; &bull; {date_str}</span>"
        f"<span style='color: #334155;'>{category}</span>"
        "</div>"
        f"<div style='margin-bottom: 8px; color: #1E293B;'>{highlighted_body}</div>"
        "<div style='display: flex; flex-wrap: wrap; gap: 6px; color: #475569; font-size: 14px;'>"
        f"<span><strong>Repeat:</strong> {repeat_signal}</span> &middot; "
        f"<span><strong>Reason:</strong> {main_reason}</span> &middot; "
        f"<span><strong>Outcome:</strong> {service_outcome}</span> &middot; "
        f"<span><strong>Issue:</strong> {issue_type}</span> &middot; "
        f"<span><strong>Alternative:</strong> {alternative}</span> &middot; "
        f"<span><strong>Need:</strong> {need_type}</span> &middot; "
        f"<span><strong>Redo/warranty:</strong> {redo}</span>"
        "</div>"
        "</div>"
    )


def render_evidence() -> None:
    """Render Screen 5: Evidence Browser."""
    st.title("Evidence Browser")
    st.write(
        "Filter and search individual Play Store reviews by AI labels and keywords. "
        "All words in the search box must appear in the review text (or enter an exact `Uxxxxx` ID)."
    )

    reviews_df = load_reviews()

    # 6 filters + all-word AND text search
    c1, c2, c3 = st.columns(3)
    with c1:
        category = st.selectbox("Category", options=["All"] + CATEGORIES, key="ev_cat")
    with c2:
        star = st.selectbox("Star rating", options=["All", "1", "2", "3", "4", "5"], key="ev_star")
    with c3:
        repeat_signal = st.selectbox(
            "Repeat signal", options=["All"] + REPEAT_SIGNALS, key="ev_repeat"
        )

    c4, c5, c6 = st.columns(3)
    with c4:
        main_reason = st.selectbox("Main reason", options=["All"] + MAIN_REASONS, key="ev_reason")
    with c5:
        alternative = st.selectbox("Alternative", options=["All"] + ALTERNATIVES, key="ev_alt")
    with c6:
        redo_or_warranty = st.selectbox(
            "Redo or warranty", options=["All", "True", "False"], key="ev_redo"
        )

    search_query = st.text_input(
        "Search review text (all words must match) or exact evidence ID (e.g. U13005)",
        value="",
        key="ev_search",
    )

    filter_sig = (
        category,
        star,
        repeat_signal,
        main_reason,
        alternative,
        redo_or_warranty,
        search_query.strip(),
    )
    if st.session_state.get("evidence_filter_sig") != filter_sig:
        st.session_state["evidence_filter_sig"] = filter_sig
        st.session_state["evidence_page"] = 1
    if "evidence_page" not in st.session_state:
        st.session_state["evidence_page"] = 1

    filtered_df = filter_evidence(
        reviews_df,
        category=category,
        star=star,
        repeat_signal=repeat_signal,
        main_reason=main_reason,
        alternative=alternative,
        redo_or_warranty=redo_or_warranty,
        search_query=search_query,
    )

    page_info = paginate_evidence(
        filtered_df,
        page=st.session_state["evidence_page"],
        page_size=EVIDENCE_PAGE_SIZE,
    )
    st.session_state["evidence_page"] = page_info["page"]

    total = page_info["total"]
    summary_col, export_col = st.columns([3, 1])
    with summary_col:
        if total == 0:
            st.caption("Matching reviews: n = 0 (small sample)")
        else:
            st.caption(
                f"Showing {page_info['start_row']}–{page_info['end_row']} of "
                f"{total:,} matching reviews ({format_count_badge(total)})"
            )
    with export_col:
        export_cols = [c for c in EXPORT_COLUMNS if c in filtered_df.columns]
        export_df = sanitize_export(filtered_df[export_cols].copy())
        if "date" in export_df.columns:
            export_df["date"] = export_df["date"].astype(str)
        csv_bytes = export_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="Download CSV",
            data=csv_bytes,
            file_name="uc_evidence_filtered.csv",
            mime="text/csv",
            disabled=(total == 0),
        )

    if total == 0:
        st.info("No reviews match the selected filters and search terms.")
        return

    # Pagination controls (25 per page)
    p_prev, p_mid, p_next = st.columns([1, 2, 1])
    with p_prev:
        st.button(
            "Previous",
            on_click=_prev_page,
            disabled=(page_info["page"] <= 1),
            width="stretch",
        )
    with p_mid:
        st.markdown(
            f"<div style='text-align: center; padding-top: 6px; font-size: 14px;'>"
            f"Page <strong>{page_info['page']}</strong> of <strong>{page_info['total_pages']}</strong>"
            f" ({EVIDENCE_PAGE_SIZE} per page)</div>",
            unsafe_allow_html=True,
        )
    with p_next:
        st.button(
            "Next",
            on_click=_next_page,
            args=(page_info["total_pages"],),
            disabled=(page_info["page"] >= page_info["total_pages"]),
            width="stretch",
        )

    for _, row in page_info["page_df"].iterrows():
        st.markdown(_format_card_html(row, search_query), unsafe_allow_html=True)
