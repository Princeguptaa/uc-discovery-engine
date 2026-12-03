"""
Cached read-only data loaders for the Urban Company Repeat-Booking Discovery Engine.

Loads strictly from data/ with no root fallback. All CSVs use keep_default_na=False
so valid label strings like "None" are never converted into NaN.
"""

from pathlib import Path
import json
from typing import Any, Dict, List
import pandas as pd
import streamlit as st

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _require_file(filename: str) -> Path:
    file_path = DATA_DIR / filename
    if not file_path.exists():
        raise FileNotFoundError(f"Required data file missing in data/: {file_path}")
    return file_path


@st.cache_data
def load_reviews() -> pd.DataFrame:
    """Load urbanco_labelled.csv strictly from data/."""
    df = pd.read_csv(_require_file("urbanco_labelled.csv"), keep_default_na=False)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    if "star" in df.columns:
        df["star"] = pd.to_numeric(df["star"], errors="coerce").astype("Int64")
    if "id" in df.columns and "evidence_id" not in df.columns:
        df["evidence_id"] = df["id"].astype(str)
    return df


@st.cache_data
def load_golden() -> pd.DataFrame:
    """Load golden_results.csv (30 researcher-labelled rows) strictly from data/."""
    return pd.read_csv(_require_file("golden_results.csv"), keep_default_na=False)


@st.cache_data
def load_holdout() -> pd.DataFrame:
    """Load holdout_results.csv (100 blind second-model audit rows) strictly from data/."""
    df = pd.read_csv(_require_file("holdout_results.csv"), keep_default_na=False)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
    return df


@st.cache_data
def load_prompt_comparison() -> List[Dict[str, Any]]:
    """Load prompt_comparison.json strictly from data/."""
    with open(_require_file("prompt_comparison.json"), "r", encoding="utf-8") as f:
        return json.load(f)


@st.cache_data
def load_funnel_inputs() -> Dict[str, int]:
    """Load funnel_inputs.json strictly from data/."""
    with open(_require_file("funnel_inputs.json"), "r", encoding="utf-8") as f:
        return json.load(f)

