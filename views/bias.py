"""Bias panel screen: negativity bias (star stratification) & silent non-returners."""

import pandas as pd
import plotly.express as px
import streamlit as st

from lib.charts import apply_mobile_chart_layout, wrap_axis_label
from lib.compute import (
    compute_bias_by_star,
    compute_bias_star_composition,
    compute_silent_non_returner_counts,
    format_count_badge,
)
from lib.constants import OUTCOME_COLORS, PALETTE, REPEAT_SIGNAL_COLORS
from lib.data_loader import load_reviews


def render_bias() -> None:
    """Render Screen 2: Bias Panel."""
    st.title("Bias Panel")
    st.write(
        "Public Play Store reviews are not a random sample of Urban Company customers. "
        "Reading counts without these two biases leads to false conclusions."
    )

    reviews_df = load_reviews()
    star_comp = compute_bias_star_composition(reviews_df)
    repeat_by_star = compute_bias_by_star(reviews_df, "repeat_signal")
    outcome_by_star = compute_bias_by_star(reviews_df, "service_outcome")
    silent_counts = compute_silent_non_returner_counts(reviews_df)

    # Part (a): Negativity bias
    st.subheader("(a) Negativity bias: public posts over-represent bad experiences")
    st.write(
        "Angry customers write far more public reviews than satisfied customers. "
        "To avoid looking only at 1-star complaints, our sample combines keyword-flagged reviews "
        "with an unflagged sample **stratified equally by star rating** (400 reviews per star, 1 to 5), "
        "and our 100-review held-out audit is also stratified equally (20 per star). "
        "Below, we show results **by star rating** so 1-star volume does not hide 4-star and 5-star patterns."
    )

    fig_comp = px.bar(
        star_comp,
        x="star",
        y="count",
        color="sample_group",
        barmode="stack",
        text="count",
        color_discrete_map={
            "Keyword-flagged": PALETTE["vermilion"],
            "Unflagged (stratified by star)": PALETTE["blue"],
        },
        labels={"star": "Play Store Star Rating", "count": "Reviews (n)", "sample_group": ""},
    )
    apply_mobile_chart_layout(fig_comp, height=340, has_legend=True, x_dtick=1)
    st.plotly_chart(fig_comp, width="stretch", config={"displayModeBar": False})
    st.caption(
        f"Total labelled sample: {format_count_badge(len(reviews_df))}. "
        "Never claim how common an issue is among all Urban Company customers from this sample."
    )

    st.markdown("#### Repeat signal by star rating (relevant reviews)")
    fig_rep = px.bar(
        repeat_by_star,
        x="star",
        y="count",
        color="repeat_signal",
        barmode="stack",
        color_discrete_map=REPEAT_SIGNAL_COLORS,
        custom_data=["share_pct", "star_total", "small_sample"],
        labels={"star": "Play Store Star Rating", "count": "Reviews (n)", "repeat_signal": ""},
    )
    apply_mobile_chart_layout(fig_rep, height=380, has_legend=True, x_dtick=1)
    st.plotly_chart(fig_rep, width="stretch", config={"displayModeBar": False})

    rep_display = repeat_by_star.copy()
    rep_display["sample_flag"] = rep_display["count"].apply(format_count_badge)
    st.dataframe(
        rep_display[["star", "repeat_signal", "count", "share_pct", "sample_flag"]].rename(
            columns={
                "star": "Star",
                "repeat_signal": "Repeat Signal",
                "count": "n",
                "share_pct": "Share within Star (%)",
                "sample_flag": "Sample Size Check",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    st.markdown("#### Service outcome by star rating (relevant reviews)")
    fig_out = px.bar(
        outcome_by_star,
        x="star",
        y="count",
        color="service_outcome",
        barmode="stack",
        color_discrete_map=OUTCOME_COLORS,
        labels={"star": "Play Store Star Rating", "count": "Reviews (n)", "service_outcome": ""},
    )
    apply_mobile_chart_layout(fig_out, height=350, has_legend=True, x_dtick=1)
    st.plotly_chart(fig_out, width="stretch", config={"displayModeBar": False})

    out_display = outcome_by_star.copy()
    out_display["sample_flag"] = out_display["count"].apply(format_count_badge)
    st.dataframe(
        out_display[["star", "service_outcome", "count", "share_pct", "sample_flag"]].rename(
            columns={
                "star": "Star",
                "service_outcome": "Service Outcome",
                "count": "n",
                "share_pct": "Share within Star (%)",
                "sample_flag": "Sample Size Check",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    st.markdown("---")

    # Part (b): Silent non-returners
    st.subheader("(b) Silent non-returners: customers who never came back leave no trace")
    st.write(
        "Many customers complete one booking, decide not to book again (or switch to a local provider), "
        "and **never write a Play Store review**. Public reviews cannot observe silent non-returners, "
        "so **qualitative user interviews are used alongside reviews** to study silent churn. "
        "Below is how many relevant reviews explicitly describe lapsing or switching versus returning."
    )

    m1, m2, m3 = st.columns(3)
    with m1:
        st.metric(
            label="Lapsing or switching",
            value=f"{silent_counts['lapse_or_switch']:,}",
        )
        st.caption(
            f"{format_count_badge(silent_counts['lapse_or_switch'])} "
            f"({silent_counts['will_not_use_again']:,} will not use again + "
            f"{silent_counts['switched']:,} switched)"
        )
    with m2:
        st.metric(
            label="Returning",
            value=f"{silent_counts['returning']:,}",
        )
        st.caption(
            f"{format_count_badge(silent_counts['returning'])} "
            "(Will use again or used again)"
        )
    with m3:
        st.metric(
            label="Unclear / single-visit only",
            value=f"{silent_counts['unclear']:,}",
        )
        st.caption(
            f"{format_count_badge(silent_counts['unclear'])} "
            "(No repeat decision stated)"
        )

    silent_df = pd.DataFrame(
        [
            {
                "Group": "Lapsing or switching",
                "n": silent_counts["lapse_or_switch"],
                "Detail": (
                    f"{silent_counts['will_not_use_again']:,} Will not use again + "
                    f"{silent_counts['switched']:,} Switched"
                ),
            },
            {
                "Group": "Returning",
                "n": silent_counts["returning"],
                "Detail": "Will use again or used again",
            },
            {
                "Group": "Unclear / single-visit only",
                "n": silent_counts["unclear"],
                "Detail": "Unclear or not about repeat use",
            },
        ]
    )
    silent_df["Group_wrapped"] = silent_df["Group"].apply(lambda g: wrap_axis_label(g, width=16))
    max_silent = int(silent_df["n"].max()) if len(silent_df) > 0 else 1
    fig_silent = px.bar(
        silent_df,
        x="Group_wrapped",
        y="n",
        color="Group",
        text=silent_df["n"].apply(lambda x: f"n = {x:,}"),
        color_discrete_map={
            "Lapsing or switching": PALETTE["vermilion"],
            "Returning": PALETTE["teal"],
            "Unclear / single-visit only": PALETTE["slate"],
        },
    )
    apply_mobile_chart_layout(fig_silent, height=320, has_legend=False, y_range=[0, max_silent * 1.18])
    fig_silent.update_layout(xaxis_title="", yaxis_title="Relevant Reviews (n)")
    fig_silent.update_traces(textposition="outside", cliponaxis=False)
    st.plotly_chart(fig_silent, width="stretch", config={"displayModeBar": False})
    st.caption(
        f"Base: {format_count_badge(silent_counts['relevant_total'])} relevant reviews. "
        "Review counts reflect vocal reviewers only; silent non-returners require interviews."
    )
