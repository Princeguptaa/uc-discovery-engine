"""Overview screen: funnel, three headline findings with n, and metric note."""

import pandas as pd
import plotly.express as px
import streamlit as st

from lib.charts import apply_mobile_chart_layout, wrap_axis_label
from lib.compute import (
    compute_funnel,
    compute_overview_headlines,
    format_count_badge,
)
from lib.constants import PALETTE
from lib.data_loader import load_funnel_inputs, load_reviews


def render_overview() -> None:
    """Render Screen 1: Overview."""
    st.title("Overview")
    st.write(
        "What public Google Play Store reviews say about why Urban Company customers "
        "do or do not book another home service within 90 days."
    )

    reviews_df = load_reviews()
    funnel_inputs = load_funnel_inputs()
    funnel_steps = compute_funnel(reviews_df, funnel_inputs)
    headlines = compute_overview_headlines(reviews_df)

    # 90-day business metric note (Spec §2 & §5.1)
    st.info(
        "**Business metric (not measured here):** Share of customers with a completed booking "
        "who complete another booking within 90 days (redos, warranty claims, and refunds do not count). "
        "**This engine does NOT measure that metric**; it shows what public reviewers say, "
        "subject to negativity bias and silent non-returners (see the **Bias Panel**)."
    )

    st.subheader("1. Review Funnel")
    cols = st.columns(4)
    for col, step in zip(cols, funnel_steps):
        with col:
            st.metric(
                label=step["step"],
                value=f"{step['count']:,}",
            )
            st.caption(f"{format_count_badge(step['count'])} — {step['note']}")

    funnel_df = pd.DataFrame(funnel_steps)
    funnel_df["step_wrapped"] = funnel_df["step"].apply(lambda s: wrap_axis_label(s, width=18))
    max_funnel = int(funnel_df["count"].max()) if len(funnel_df) > 0 else 1
    fig = px.bar(
        funnel_df,
        x="count",
        y="step_wrapped",
        orientation="h",
        text=funnel_df["count"].apply(lambda x: f"n = {x:,}"),
        color_discrete_sequence=[PALETTE["blue"]],
    )
    apply_mobile_chart_layout(fig, height=280, has_legend=False, x_range=[0, max_funnel * 1.35])
    fig.update_layout(
        yaxis={
            "categoryorder": "array",
            "categoryarray": list(reversed(funnel_df["step_wrapped"].tolist())),
            "automargin": True,
            "tickfont": {"size": 14},
        },
        xaxis_title="Reviews (n)",
        yaxis_title="",
    )
    fig.update_traces(textposition="outside", cliponaxis=False)
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    st.subheader("2. Three Headline Findings")
    c1, c2, c3 = st.columns(3)

    with c1:
        st.markdown("**1. Lapsing and switching outweigh stated returns in public posts**")
        st.metric(
            label=f"Lapse or switch vs return ({format_count_badge(headlines['explicit_total'])})",
            value=f"{headlines['lapse_or_switch_total']:,} vs {headlines['return_total']:,}",
        )
        st.write(
            f"Among relevant reviews with an explicit repeat signal "
            f"({format_count_badge(headlines['explicit_total'])}), "
            f"**{headlines['will_not_use_again_n']:,}** say they will not use Urban Company again and "
            f"**{headlines['switched_n']:,}** switched to a local provider or another app, "
            f"while **{headlines['return_total']:,}** say they used it again or will return. "
            f"*Public reviews over-represent bad experiences — this is not a customer-wide repeat rate.*"
        )

    with c2:
        st.markdown("**2. Different reasons drive lapse vs return**")
        st.metric(
            label=f"Top lapse reason ({format_count_badge(headlines['top_lapse_reason_n'])})",
            value=headlines["top_lapse_reason"],
        )
        st.write(
            f"Among explicit lapse/switch reviews ({format_count_badge(headlines['lapse_or_switch_total'])}), "
            f"the top stated reason is **{headlines['top_lapse_reason']}** "
            f"({format_count_badge(headlines['top_lapse_reason_n'])}), followed by "
            f"**{headlines['second_lapse_reason']}** "
            f"({format_count_badge(headlines['second_lapse_reason_n'])}). "
            f"Among returning reviewers ({format_count_badge(headlines['return_total'])}), "
            f"the top stated reason is **{headlines['top_return_reason']}** "
            f"({format_count_badge(headlines['top_return_reason_n'])})."
        )

    with c3:
        st.markdown("**3. Redo/warranty visits and single-visit reviews are separated**")
        st.metric(
            label=f"Redo / warranty flagged ({format_count_badge(headlines['redo_count'])})",
            value=f"{headlines['redo_count']:,}",
        )
        st.write(
            f"Among relevant reviews ({format_count_badge(headlines['relevant_total'])}), "
            f"**{headlines['redo_count']:,}** describe a redo or warranty follow-up (not a repeat booking), "
            f"and **{headlines['unclear_count']:,}** give no explicit repeat signal (single-visit feedback only)."
        )
