"""Return vs Lapse screen: repeat_signal by category & star, main_reason, and alternatives."""

import plotly.express as px
import streamlit as st

from lib.charts import apply_mobile_chart_layout, wrap_axis_label
from lib.compute import (
    compute_alternatives,
    compute_main_reasons,
    compute_main_reasons_by_repeat,
    compute_repeat_by_category,
    compute_repeat_by_star,
    format_count_badge,
    get_relevant_df,
)
from lib.constants import PALETTE, REPEAT_SIGNAL_COLORS
from lib.data_loader import load_golden, load_holdout, load_reviews


def _make_stacked_category_chart(df, y_col: str, color_col: str, color_map: dict, title_x: str):
    """Build a horizontal stacked bar chart ordered by category total descending."""
    plot_df = df.copy()
    plot_df["y_wrapped"] = plot_df[y_col].apply(lambda s: wrap_axis_label(s, width=20))
    cat_order = (
        plot_df[["y_wrapped", "category_total"]]
        .drop_duplicates()
        .sort_values("category_total", ascending=True)["y_wrapped"]
        .tolist()
    )
    fig = px.bar(
        plot_df,
        x="count",
        y="y_wrapped",
        color=color_col,
        orientation="h",
        barmode="stack",
        color_discrete_map=color_map,
        custom_data=["share_pct", "category_total", "small_sample"],
        labels={"y_wrapped": "", "count": title_x, color_col: ""},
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
    return fig


def render_return_vs_lapse() -> None:
    """Render Screen 3: Return vs Lapse."""
    st.title("Return vs Lapse")
    st.write(
        "Breakdown of explicit repeat signals (`Will use again or used again`, "
        "`Will not use again`, `Switched to a local provider or another app`) and "
        "`Unclear or not about repeat use` across relevant reviews."
    )

    reviews_df = load_reviews()
    relevant_total = len(get_relevant_df(reviews_df))
    st.caption(
        f"Analytical base: {format_count_badge(relevant_total)} relevant reviews. "
        "Counts reflect public Play Store reviewers only, not all Urban Company customers."
    )

    repeat_by_cat = compute_repeat_by_category(reviews_df)
    repeat_by_star = compute_repeat_by_star(reviews_df)
    reasons_df = compute_main_reasons(reviews_df)
    reasons_by_rep = compute_main_reasons_by_repeat(reviews_df)
    alt_df = compute_alternatives(reviews_df)

    # 1. Repeat signal by category
    st.subheader("1. Repeat signal by category")
    fig_cat = _make_stacked_category_chart(
        repeat_by_cat,
        y_col="category",
        color_col="repeat_signal",
        color_map=REPEAT_SIGNAL_COLORS,
        title_x="Relevant Reviews (n)",
    )
    st.plotly_chart(fig_cat, width="stretch", config={"displayModeBar": False})

    cat_display = repeat_by_cat.copy()
    cat_display["sample_flag"] = cat_display["count"].apply(format_count_badge)
    st.dataframe(
        cat_display[
            ["category", "repeat_signal", "count", "category_total", "share_pct", "sample_flag"]
        ].rename(
            columns={
                "category": "Category",
                "repeat_signal": "Repeat Signal",
                "count": "n",
                "category_total": "Category n",
                "share_pct": "Share (%)",
                "sample_flag": "Sample Size Check",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    # 2. Repeat signal by star
    st.subheader("2. Repeat signal by star rating")
    fig_star = px.bar(
        repeat_by_star,
        x="star",
        y="count",
        color="repeat_signal",
        barmode="stack",
        color_discrete_map=REPEAT_SIGNAL_COLORS,
        custom_data=["share_pct", "star_total", "small_sample"],
        labels={
            "star": "Play Store Star Rating",
            "count": "Relevant Reviews (n)",
            "repeat_signal": "",
        },
    )
    apply_mobile_chart_layout(fig_star, height=380, has_legend=True, x_dtick=1)
    st.plotly_chart(fig_star, width="stretch", config={"displayModeBar": False})

    star_display = repeat_by_star.copy()
    star_display["sample_flag"] = star_display["count"].apply(format_count_badge)
    st.dataframe(
        star_display[
            ["star", "repeat_signal", "count", "star_total", "share_pct", "sample_flag"]
        ].rename(
            columns={
                "star": "Star",
                "repeat_signal": "Repeat Signal",
                "count": "n",
                "star_total": "Star n",
                "share_pct": "Share (%)",
                "sample_flag": "Sample Size Check",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    # 3. Main reason counts + directional note
    st.subheader("3. Main reason stated")
    golden_df = load_golden()
    holdout_df = load_holdout()
    golden_reason_pct = round(
        (golden_df["h_reason"] == golden_df["main_reason"]).mean() * 100
    )
    holdout_reason_pct = round(
        (holdout_df["audit_reason"] == holdout_df["main_reason"]).mean() * 100
    )
    st.warning(
        f"**Directional only:** `main_reason` agreement is **{golden_reason_pct}% golden** "
        f"({int((golden_df['h_reason'] == golden_df['main_reason']).sum())}/{len(golden_df)}) / "
        f"**{holdout_reason_pct}% holdout** "
        f"({int((holdout_df['audit_reason'] == holdout_df['main_reason']).sum())}/{len(holdout_df)}). "
        "Use these counts as directional themes, not exact prevalence."
    )

    reasons_plot = reasons_df.sort_values("count", ascending=True).copy()
    reasons_plot["y_wrapped"] = reasons_plot["main_reason"].apply(lambda s: wrap_axis_label(s, width=20))
    reasons_plot["badge"] = reasons_plot["count"].apply(format_count_badge)
    max_reason_n = int(reasons_plot["count"].max()) if len(reasons_plot) > 0 else 1
    fig_reasons = px.bar(
        reasons_plot,
        x="count",
        y="y_wrapped",
        orientation="h",
        text="badge",
        color_discrete_sequence=[PALETTE["blue"]],
        labels={"y_wrapped": "", "count": "Relevant Reviews (n)"},
    )
    fig_reasons.update_traces(textposition="outside", cliponaxis=False)
    apply_mobile_chart_layout(fig_reasons, height=360, has_legend=False, x_range=[0, max_reason_n * 1.45])
    st.plotly_chart(fig_reasons, width="stretch", config={"displayModeBar": False})

    st.markdown("#### Main reason by repeat group")
    reasons_rep_display = reasons_by_rep.copy()
    reasons_rep_display["sample_flag"] = reasons_rep_display["count"].apply(format_count_badge)
    st.dataframe(
        reasons_rep_display[
            ["repeat_group", "main_reason", "count", "group_total", "share_pct", "sample_flag"]
        ].rename(
            columns={
                "repeat_group": "Repeat Group",
                "main_reason": "Main Reason",
                "count": "n",
                "group_total": "Group n",
                "share_pct": "Share (%)",
                "sample_flag": "Sample Size Check",
            }
        ),
        width="stretch",
        hide_index=True,
    )

    # 4. Alternatives named
    st.subheader("4. Alternatives named")
    alt_lookup = {row["alternative"]: int(row["count"]) for _, row in alt_df.iterrows()}
    named_alts = ["Local provider", "Other app", "Neighbour or family"]
    alt_cols = st.columns(3)
    for col, alt_name in zip(alt_cols, named_alts):
        alt_n = alt_lookup.get(alt_name, 0)
        with col:
            st.metric(label=alt_name, value=f"{alt_n:,}")
            st.caption(format_count_badge(alt_n))

    alt_plot = alt_df.sort_values("count", ascending=True).copy()
    alt_plot["y_wrapped"] = alt_plot["alternative"].apply(lambda s: wrap_axis_label(s, width=18))
    alt_plot["badge"] = alt_plot["count"].apply(format_count_badge)
    max_alt_n = int(alt_plot["count"].max()) if len(alt_plot) > 0 else 1
    fig_alt = px.bar(
        alt_plot,
        x="count",
        y="y_wrapped",
        orientation="h",
        text="badge",
        color="alternative",
        color_discrete_map={
            "None": PALETTE["slate"],
            "Local provider": PALETTE["orange"],
            "Other app": PALETTE["purple"],
            "Neighbour or family": PALETTE["sky"],
        },
        labels={"y_wrapped": "", "count": "Relevant Reviews (n)"},
    )
    fig_alt.update_traces(textposition="outside", cliponaxis=False)
    apply_mobile_chart_layout(fig_alt, height=300, has_legend=False, x_range=[0, max_alt_n * 1.45])
    st.plotly_chart(fig_alt, width="stretch", config={"displayModeBar": False})

    alt_display = alt_df.copy()
    alt_display["sample_flag"] = alt_display["count"].apply(format_count_badge)
    st.dataframe(
        alt_display[["alternative", "count", "share_pct", "sample_flag"]].rename(
            columns={
                "alternative": "Alternative Named",
                "count": "n",
                "share_pct": "Share of Relevant (%)",
                "sample_flag": "Sample Size Check",
            }
        ),
        width="stretch",
        hide_index=True,
    )
