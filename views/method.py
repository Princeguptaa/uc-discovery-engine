"""Method and quality screen: dynamically computed pipeline, golden, holdout, and AI Gate metrics."""

import pandas as pd
import plotly.express as px
import streamlit as st

from lib.charts import apply_mobile_chart_layout, wrap_axis_label
from lib.compute import format_count_badge
from lib.constants import PALETTE
from lib.data_loader import (
    load_funnel_inputs,
    load_golden,
    load_holdout,
    load_prompt_comparison,
    load_reviews,
)
from lib.quality import (
    compute_golden_metrics,
    compute_holdout_metrics,
    compute_pipeline_counts,
    evaluate_ai_gate,
    format_prompt_comparison,
)


def render_method() -> None:
    """Render Screen 8: Method and Quality."""
    st.title("Method and Quality")
    st.write(
        "How reviews are sampled, labelled, audited against researcher and blind-audit benchmarks, "
        "and gated before live AI features are enabled."
    )

    reviews_df = load_reviews()
    funnel_inputs = load_funnel_inputs()
    golden_df = load_golden()
    holdout_df = load_holdout()
    prompt_comp = load_prompt_comparison()

    pipeline = compute_pipeline_counts(reviews_df, funnel_inputs)
    golden = compute_golden_metrics(golden_df)
    holdout = compute_holdout_metrics(holdout_df)
    gate = evaluate_ai_gate(holdout_df)
    prompt_df = format_prompt_comparison(prompt_comp)

    # Prominent AI Gate banner
    gate_msg = (
        f"**AI Gate Status: {gate['status']}** — Held-out `repeat_signal` agreement is "
        f"**{gate['repeat_agreement_pct']:.1f}%** ({gate['repeat_denominator']}, "
        f"threshold >= {int(gate['min_agreement'] * 100)}%) and AI Macro-F1 "
        f"(**{gate['ai_macro_f1_3dp']:.3f}**) exceeds the keyword baseline Macro-F1 "
        f"(**{gate['kw_macro_f1_3dp']:.3f}**)."
    )
    if gate["is_on"]:
        st.success(gate_msg)
    else:
        st.warning(
            gate_msg + " Live AI pages are in saved-example fallback mode."
        )

    # 1. Pipeline summary
    st.subheader("1. Data pipeline and counts")
    p_cols = st.columns(5)
    stage_cards = [
        ("Reviews pulled", pipeline["pulled"]),
        ("Labelled sample", pipeline["in_labelled_sample"]),
        ("Successfully labelled", pipeline["labelled_rows"]),
        ("Relevant", pipeline["relevant"]),
        ("With repeat signal", pipeline["with_repeat_signal"]),
    ]
    for col, (label, count) in zip(p_cols, stage_cards):
        with col:
            st.metric(label=label, value=f"{count:,}")
            st.caption(format_count_badge(count))

    st.caption(
        f"Note: {format_count_badge(pipeline['unlabelled_dropped'])} rows in the sample "
        "remained blank due to API drops during batch labelling."
    )

    # 2. Golden set
    st.subheader(f"2. Golden set ({format_count_badge(golden['n'])})")
    st.write(
        "Researcher-labelled benchmark used for prompt iteration across categories, "
        "repeat signals, and stated main reasons."
    )
    golden_table = pd.DataFrame(
        [
            {
                "Field": row["field"],
                "Matched / Total": row["denominator"],
                "Agreement (%)": f"{row['agreement_pct']:.1f}%",
                "Sample Check": format_count_badge(row["total"]),
            }
            for row in golden["fields"]
        ]
    )
    st.dataframe(golden_table, width="stretch", hide_index=True)

    # 3. Prompt & model comparison
    st.subheader("3. Prompt and model comparison")
    st.dataframe(prompt_df, width="stretch", hide_index=True)

    # 4. Held-out blind audit + keyword baseline
    st.subheader(
        f"4. Held-out blind audit ({format_count_badge(holdout['n'])}, stratified equally per star)"
    )
    st.write(
        "Independent blind audit performed before final tuning, compared against the "
        "deterministic keyword baseline (`kw_repeat`)."
    )
    holdout_rows = holdout["fields"] + [holdout["keyword_baseline"]]
    holdout_table = pd.DataFrame(
        [
            {
                "Field": row["field"],
                "Matched / Total": row["denominator"],
                "Agreement (%)": f"{row['agreement_pct']:.1f}%",
                "Sample Check": format_count_badge(row["total"]),
            }
            for row in holdout_rows
        ]
    )
    st.dataframe(holdout_table, width="stretch", hide_index=True)

    m1, m2, m3 = st.columns(3)
    with m1:
        st.metric(
            label="AI Macro-F1 (4 classes)",
            value=f"{holdout['ai_macro_f1_3dp']:.3f}",
        )
        st.caption(f"Raw repeat agreement: {gate['repeat_denominator']}")
    with m2:
        st.metric(
            label="Keyword Baseline Macro-F1",
            value=f"{holdout['kw_macro_f1_3dp']:.3f}",
        )
        st.caption(f"Raw repeat agreement: {gate['kw_denominator']}")
    with m3:
        delta = holdout["ai_macro_f1"] - holdout["kw_macro_f1"]
        st.metric(
            label="Macro-F1 Lift vs Keyword",
            value=f"{delta:+.3f}",
        )
        st.caption(format_count_badge(holdout["n"]))

    # Per-class F1 chart & table explaining why Macro-F1 matters
    ai_cls_df = pd.DataFrame(holdout["ai_per_class"]).assign(Method="AI (Prompt C)")
    kw_cls_df = pd.DataFrame(holdout["kw_per_class"]).assign(Method="Keyword baseline")
    f1_compare = pd.concat([ai_cls_df, kw_cls_df], ignore_index=True)
    f1_compare["class_wrapped"] = f1_compare["class"].apply(lambda s: wrap_axis_label(s, width=20))

    fig_f1 = px.bar(
        f1_compare,
        x="f1",
        y="class_wrapped",
        color="Method",
        barmode="group",
        orientation="h",
        color_discrete_map={
            "AI (Prompt C)": PALETTE["blue"],
            "Keyword baseline": PALETTE["orange"],
        },
        labels={"f1": "Class F1 Score", "class_wrapped": "", "Method": ""},
    )
    apply_mobile_chart_layout(fig_f1, height=360, has_legend=True, x_range=[0, 1.05])
    st.plotly_chart(fig_f1, width="stretch", config={"displayModeBar": False})

    merged_cls = ai_cls_df[
        ["class", "support", "f1"]
    ].rename(columns={"f1": "AI F1"}).merge(
        kw_cls_df[["class", "f1"]].rename(columns={"f1": "Keyword F1"}),
        on="class",
    )
    merged_cls["Support Check"] = merged_cls["support"].apply(format_count_badge)
    st.dataframe(
        merged_cls.rename(columns={"class": "Repeat Signal Class", "support": "Support (n)"}),
        width="stretch",
        hide_index=True,
    )

    # 5. Documented AI errors & corrections
    st.subheader("5. AI errors found and how Prompt C corrected them")
    v1_row = next((r for r in prompt_comp if r.get("set") == "holdout_v1"), {})
    v2_row = next((r for r in prompt_comp if r.get("set") == "holdout_v2"), {})
    v1_rep = v1_row.get("repeat")
    v2_rep = v2_row.get("repeat")
    v1_reason = v1_row.get("reason")
    v2_reason = v2_row.get("reason")

    repeat_shift = (
        f" (raising held-out repeat agreement from {v1_rep}% to {v2_rep}%)"
        if v1_rep is not None and v2_rep is not None
        else ""
    )
    reason_shift = (
        f" (improving held-out main_reason agreement from {v1_reason}% to {v2_reason}%)"
        if v1_reason is not None and v2_reason is not None
        else ""
    )

    st.markdown(
        f"""
1. **Over-inferring repeat intent from single-visit praise or complaints:** Early prompts treated 1-star complaints as quitting and 5-star praise as returning. Prompt C added strict rules requiring explicit past repeat use, future booking intent, quitting/uninstalling, or switching{repeat_shift}.
2. **Confusing redo or warranty follow-ups with repeat bookings:** Reviews stating that a problem returned or asking for a rework were misclassified as repeat bookings. Prompt C explicitly separates `redo_or_warranty = true` from repeat bookings.
3. **Ambiguous `main_reason` scope:** Earlier prompts left unclear whether `main_reason` applied when `repeat_signal` was unclear. Prompt C clarified picking the primary stated reason (or `"Not stated"`) across all relevant reviews{reason_shift}.
        """.strip()
    )

    # 6. Limits
    st.subheader("6. Known limitations")
    st.markdown(
        f"""
- **Play Store reviews only:** Does not cover in-app ratings, support tickets, or Urban Company's internal 90-day booking logs.
- **Negativity bias:** Public reviews over-represent extreme complaints; unflagged sampling is stratified equally by star to reduce 1-star skew.
- **Silent non-returners:** Customers who complete one booking and never return without leaving a review are invisible here and require qualitative interviews.
- **API-drop unlabelled rows:** {format_count_badge(pipeline['unlabelled_dropped'])} rows out of {pipeline['in_labelled_sample']:,} remained blank due to transient batch API drops.
- **Language & length limits:** Reviews skew toward English and Hinglish and are truncated to 500 characters for labelling.
- **No longitudinal tracking:** Reviews are independent snapshots; the dataset cannot track a single customer across bookings.
        """.strip()
    )
