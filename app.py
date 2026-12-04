"""
Urban Company Repeat-Booking Discovery Engine - Main Application Entrypoint.

Single custom router across views/ with minimum 14px typography,
375px mobile support, and the persistent research footer.
"""

import streamlit as st

from lib.constants import APP_SHORT_TITLE, APP_TITLE, FOOTER_TEXT, NAV_VIEWS
from views.ask import render_ask
from views.bias import render_bias
from views.categories import render_categories
from views.evidence import render_evidence
from views.method import render_method
from views.overview import render_overview
from views.return_vs_lapse import render_return_vs_lapse
from views.tryit import render_tryit

st.set_page_config(
    page_title=APP_TITLE,
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Minimum 14px typography and 375px mobile responsiveness
st.markdown(
    """
    <style>
    html, body, [data-testid="stMarkdownContainer"] p,
    [data-testid="stMarkdownContainer"] li,
    [data-testid="stWidgetLabel"] p,
    label, input, select, textarea, td, th, .stCaption, small {
        font-size: 14px !important;
    }
    h1 { font-size: 1.75rem !important; }
    h2 { font-size: 1.35rem !important; }
    h3 { font-size: 1.15rem !important; }
    h4 { font-size: 1.05rem !important; }
    .stCaption {
        color: #475569 !important;
    }
    mark {
        background-color: #FEF08A;
        color: #1E293B;
        padding: 0 2px;
        border-radius: 2px;
    }
    .stButton > button, .stDownloadButton > button {
        font-size: 14px !important;
        white-space: normal !important;
        height: auto !important;
        min-height: 38px !important;
        line-height: 1.35 !important;
    }
    [data-testid="stDataFrame"] {
        max-width: 100%;
        overflow-x: auto;
    }
    @media (max-width: 480px) {
        .block-container {
            padding-left: 0.75rem !important;
            padding-right: 0.75rem !important;
            padding-top: 1.25rem !important;
            max-width: 100vw !important;
            overflow-x: hidden !important;
        }
        [data-testid="stMetricValue"] {
            font-size: 1.25rem !important;
            white-space: normal !important;
            overflow-wrap: anywhere !important;
        }
        [data-testid="stMetricLabel"] {
            font-size: 14px !important;
            white-space: normal !important;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if "nav_radio" not in st.session_state:
    st.session_state["nav_radio"] = "Overview"
if "ai_call_count" not in st.session_state:
    st.session_state["ai_call_count"] = 0

st.sidebar.title(APP_SHORT_TITLE)
nav_selection = st.sidebar.radio(
    "Navigation",
    options=NAV_VIEWS,
    key="nav_radio",
)

VIEW_DISPATCHER = {
    "Overview": render_overview,
    "Bias Panel": render_bias,
    "Return vs Lapse": render_return_vs_lapse,
    "Categories": render_categories,
    "Evidence Browser": render_evidence,
    "Ask the Data": render_ask,
    "Try It": render_tryit,
    "Method and Quality": render_method,
}

render_fn = VIEW_DISPATCHER.get(nav_selection, render_overview)
render_fn()

st.markdown("---")
st.markdown(
    f"<div style='text-align: center; color: #475569; font-size: 14px; padding: 8px 0;'>"
    f"{FOOTER_TEXT}"
    f"</div>",
    unsafe_allow_html=True,
)
