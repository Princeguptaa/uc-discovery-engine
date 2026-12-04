"""Categories screen: need_type (recurring vs episodic) and repeat_signal by category."""

import plotly.express as px
import streamlit as st

from lib.charts import apply_mobile_chart_layout, wrap_axis_label
from lib.compute import (
    compute_need_type_by_category,
    compute_repeat_by_category,
    format_count_badge,
    get_relevant_df,
)
from lib.constants import NEED_TYPE_COLORS, REPEAT_SIGNAL_COLORS
from lib.data_loader import load_reviews


def _render_category_breakdown(
    df,
    breakdown_col: str,
    color_map: dict,
    breakdown_label: str,
) -> None:
    """Render a colour-blind-safe horizontal stacked bar chart and table with n and small-sample badges."""
    plot_df = df.copy()
    plot_df["category_wrapped"] = plot_df["category"].apply(lambda s: wrap_axis_label(s, width=20))
    cat_order = (
        plot_df[["category_wrapped", "category_total"]]
        .drop_duplicates()
        .sort_values("category_total", ascending=True)["category_wrapped"]
        .tolist()
    )
    fig = px.bar(
        plot_df,
        x="count",
        y="category_wrapped",
        color=breakdown_col,
        orientation="h",
        barmode="stack",
        color_discrete_map=color_map,
        custom_data=["share_pct", "category_total", "small_sample"],
        labels={"category_wrapped": "", "count": "Relevant Reviews (n)", breakdown_col: ""},
    )
    fig.update_traces(
        hovertemplate=(
            "<b>%{y}</b><br>"
            "n = %{x:,} (%{customdata[0]:.1f}% of %{customdata[1]:,})<extra></extra>"
        )
    )
    apply_mobile_chart_layout(fig, height=410, has_legend=True)
    fig.update_layout(
        yaxis={"categoryorder": "array", "categoryarray": cat_order, "automargin": True, "tickfont": {"size": 14}},
    )
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

    display_df = df.copy()
    display_df["sample_flag"] = display_df["count"].apply(format_count_badge)
    st.dataframe(
        display_df[
            ["category", breakdown_col, "count", "category_total", "share_pct", "sample_flag"]
        ].rename(
            columns={
                "category": "Category",
                breakdown_col: breakdown_label,
                "count": "n",
                "category_total": "Category n",
                "share_pct": "Share (%)",
                "sample_flag": "Sample Size Check",
            }
        ),
        width="stretch",
        hide_index=True,
    )


def render_categories() -> None:
    """Render Screen 4: Categories."""
    st.title("Categories")
    st.write(
        "Comparison of `need_type` (recurring and planned vs episodic and reactive) "
        "and `repeat_signal` across service categories."
    )

    reviews_df = load_reviews()
    relevant_total = len(get_relevant_df(reviews_df))
    st.caption(
        f"Analytical base: {format_count_badge(relevant_total)} relevant reviews. "
        "Every group with n < 30 is marked 'small sample'."
    )

    need_by_cat = compute_need_type_by_category(reviews_df)
    repeat_by_cat = compute_repeat_by_category(reviews_df)

    cat_totals = (
        need_by_cat[["category", "category_total"]]
        .drop_duplicates()
        .sort_values("category_total", ascending=False)
    )
    st.markdown("#### Category sample sizes (relevant reviews)")
    top_cols = st.columns(3)
    for idx, (_, row) in enumerate(cat_totals.iterrows()):
        with top_cols[idx % 3]:
            st.metric(
                label=row["category"],
                value=f"{int(row['category_total']):,}",
            )
            st.caption(format_count_badge(int(row["category_total"])))

    st.subheader("1. Need type by category (recurring vs episodic)")
    _render_category_breakdown(
        need_by_cat,
        breakdown_col="need_type",
        color_map=NEED_TYPE_COLORS,
        breakdown_label="Need Type",
    )

    st.subheader("2. Repeat signal by category")
    _render_category_breakdown(
        repeat_by_cat,
        breakdown_col="repeat_signal",
        color_map=REPEAT_SIGNAL_COLORS,
        breakdown_label="Repeat Signal",
    )
