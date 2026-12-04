"""Ask the Data screen: STATS + <=150 examples Q&A with citation validation and fallback."""

import html
import streamlit as st

from lib.ai_client import get_ai_status, run_ask_data
from lib.data_loader import load_holdout, load_reviews
from lib.fallback_examples import get_ask_fallback_qa

SUGGESTED_QUESTIONS = [
    "Why do reviewers say they will not use Urban Company again or switched?",
    "What alternatives do switching reviewers mention?",
    "How do returning reviewers differ, and how common are redo/warranty complaints?",
]


def _set_question(q: str) -> None:
    st.session_state["ask_question_input"] = q
    st.session_state["ask_trigger"] = True


def render_ask() -> None:
    """Render Screen 6: Ask the Data."""
    st.title("Ask the Data")
    st.write(
        "Ask questions about why public reviewers return, lapse, or switch. "
        "Answers use code-computed STATS and up to 150 matching reviews with verified `Uxxxxx` citations."
    )

    reviews_df = load_reviews()
    holdout_df = load_holdout()
    status = get_ai_status(holdout_df)

    st.caption(
        f"AI Gate: **{status['gate']['status']}** · "
        f"Session quota: **{status['session_used']}/{status['session_cap']}** · "
        f"Daily UTC quota: **{status['daily_used']}/{status['daily_cap']}** · "
        "Out-of-scope questions and advice requests are declined."
    )

    st.markdown("**Suggested questions:**")
    q_cols = st.columns(len(SUGGESTED_QUESTIONS))
    for idx, (col, q_text) in enumerate(zip(q_cols, SUGGESTED_QUESTIONS)):
        with col:
            st.button(
                q_text,
                key=f"ask_suggested_{idx}",
                on_click=_set_question,
                args=(q_text,),
                width="stretch",
            )

    question = st.text_input(
        "Or ask your own question about this review dataset",
        key="ask_question_input",
        placeholder="e.g. Which issues appear most often in AC or appliance repair?",
    )
    clicked_ask = st.button("Ask", type="primary")
    triggered = clicked_ask or bool(st.session_state.pop("ask_trigger", False))

    if triggered:
        if not str(question or "").strip():
            st.info("Please enter a question or click one of the suggested questions.")
            return

        res = run_ask_data(question, reviews_df, holdout_df)
        if res["ok"]:
            data = res["data"]
            st.caption(
                f"Live answer from `{html.escape(str(res['model_used']))}` "
                f"(STATS + {data['example_count']} matching reviews)"
            )
            st.markdown(data["answer"])
        elif res["mode"] == "malformed":
            st.warning(res["message"])
        else:
            st.info(res["message"])
            fb = get_ask_fallback_qa(reviews_df, question)
            selected = fb["selected"]
            st.markdown(f"**Saved Q&A:** {selected['question']}")
            st.markdown(selected["answer"])
    elif not status["live_enabled"]:
        st.info(
            "Live AI is currently in saved-example fallback mode "
            f"({status['reason'].replace('_', ' ')}). Showing verified saved Q&A grounded in dataset STATS."
        )
        fb = get_ask_fallback_qa(reviews_df)
        for item in fb["all_examples"]:
            st.markdown(f"**Q:** {item['question']}")
            st.markdown(item["answer"])
            st.markdown("---")
