"""Unit and mocked-Gemini tests for lib/labeller.py, lib/ai_client.py, and lib/fallback_examples.py."""

from concurrent.futures import ThreadPoolExecutor
import json
import logging
from types import SimpleNamespace
from google.genai import types
import streamlit as st

from lib.ai_client import (
    AI_TIMEOUT_MS,
    DAILY_AI_CAP,
    MODEL_CHAIN,
    SESSION_AI_CAP,
    DailyQuotaTracker,
    ModelPreferenceCache,
    _default_client_factory,
    run_ask_data,
    run_tryit_labelling,
)
from lib.compute import build_ask_stats, select_relevant_examples
from lib.data_loader import load_holdout, load_reviews
from lib.fallback_examples import get_ask_fallback_qa, get_tryit_fallback_examples
from lib.labeller import (
    DEF,
    PROMPT_C,
    check_tryit_quality,
    norm,
)


def _make_mock_client_factory(responses):
    """Build a mock genai.Client factory recording called models and returning scripted responses/exceptions."""
    called_models = []

    class _MockModels:
        def generate_content(self, model, contents, config=None):
            called_models.append(model)
            action = responses.pop(0) if len(responses) > 1 else responses[0]
            if isinstance(action, Exception):
                raise action
            return SimpleNamespace(text=action)

    class _MockClient:
        def __init__(self):
            self.models = _MockModels()

    return (lambda api_key: _MockClient()), called_models


def test_prompt_c_and_norm_behavior():
    assert "Rules for repeat_signal (STRICT):" in PROMPT_C
    assert '7. main_reason: pick the primary reason stated in the review' in PROMPT_C

    normalized = norm(
        {
            "id": "TRY01",
            "category": "InvalidCategory",
            "repeat_signal": "Will not use again",
            "main_reason": "Unknown",
            "redo_or_warranty": True,
            "relevant": True,
            "evidence": "x" * 200,
        }
    )
    assert normalized["category"] == DEF["category"]
    assert normalized["repeat_signal"] == "Will not use again"
    assert normalized["main_reason"] == DEF["main_reason"]
    assert normalized["redo_or_warranty"] is True
    assert normalized["relevant"] is True
    assert len(normalized["evidence"]) == 140


def test_tryit_borderline_quality_gate():
    review = "Booked AC repair twice and technician arrived on time. Will book again."
    ok_res = check_tryit_quality(review, {"evidence": "Will book again"})
    assert ok_res["is_borderline"] is False

    missing_res = check_tryit_quality(review, {"evidence": "Customer demanded refund"})
    assert missing_res["is_borderline"] is True
    assert missing_res["status"] == "Borderline, needs a human check"

    empty_res = check_tryit_quality(review, {"evidence": ""})
    assert empty_res["is_borderline"] is True
    assert empty_res["status"] == "Borderline, needs a human check"


def test_build_ask_stats_and_select_relevant_examples():
    reviews_df = load_reviews()
    stats = build_ask_stats(reviews_df)
    assert stats["relevant_total"] == 5349
    assert stats["explicit_repeat_total"] == 2140
    assert sum(stats["repeat_signal_counts"].values()) == 5349

    examples = select_relevant_examples(reviews_df, "AC gas leak extra charges", limit=150)
    assert len(examples) == 150
    assert all(ex["evidence_id"].startswith("U") for ex in examples)
    assert all("confidence" not in ex for ex in examples)


def test_session_cap_stops_at_10():
    st.session_state["ai_call_count"] = 0
    holdout_df = load_holdout()
    tracker = DailyQuotaTracker(daily_cap=300)

    valid_json = json.dumps(
        [
            {
                "id": "TRY01",
                "category": "AC or appliance repair",
                "repeat_signal": "Will use again or used again",
                "main_reason": "Easy and convenient",
                "service_outcome": "Good",
                "issue_type": "None",
                "alternative": "None",
                "need_type": "Episodic and reactive",
                "redo_or_warranty": False,
                "relevant": True,
                "evidence": "Will book again",
            }
        ]
    )
    factory, called = _make_mock_client_factory([valid_json])

    for _ in range(SESSION_AI_CAP):
        res = run_tryit_labelling(
            "Great service. Will book again.",
            holdout_df,
            tracker=tracker,
            client_factory=factory,
            api_key="test-key",
        )
        assert res["ok"] is True

    assert st.session_state["ai_call_count"] == 10
    assert tracker.get_count() == 10
    assert len(called) == 10

    # 11th call is blocked before calling Gemini
    res_11 = run_tryit_labelling(
        "Great service. Will book again.",
        holdout_df,
        tracker=tracker,
        client_factory=factory,
        api_key="test-key",
    )
    assert res_11["ok"] is False
    assert res_11["mode"] == "fallback"
    assert res_11["reason"] == "session_cap"
    assert len(called) == 10


def test_daily_cap_300_utc_rollover_and_thread_safety():
    current_day = ["2026-12-04"]
    tracker = DailyQuotaTracker(daily_cap=DAILY_AI_CAP, date_fn=lambda: current_day[0])

    # Concurrent reservations beyond 300 should allow strictly 300
    with ThreadPoolExecutor(max_workers=16) as pool:
        results = list(pool.map(lambda _: tracker.reserve(), range(340)))

    successes = [r for r in results if r is not None]
    assert len(successes) == 300
    assert tracker.get_count() == 300
    assert tracker.remaining() == 0

    # UTC date rollover resets count to 0
    current_day[0] = "2026-12-05"
    assert tracker.get_count() == 0
    assert tracker.remaining() == 300
    assert tracker.reserve() == "2026-12-05"


def test_timeout_triggers_model_chain_then_fallback_without_raw_error():
    st.session_state["ai_call_count"] = 0
    holdout_df = load_holdout()
    tracker = DailyQuotaTracker(daily_cap=300)

    errors = [TimeoutError("15s timeout secret-token-xyz") for _ in MODEL_CHAIN]
    factory, called = _make_mock_client_factory(errors)

    res = run_tryit_labelling(
        "Technician was late.",
        holdout_df,
        tracker=tracker,
        client_factory=factory,
        api_key="test-key",
        model_cache=ModelPreferenceCache(),
    )
    assert called == MODEL_CHAIN
    assert res["ok"] is False
    assert res["mode"] == "fallback"
    assert res["reason"] == "api_error"
    assert "secret-token-xyz" not in res["message"]
    assert "TimeoutError" not in res["message"]
    assert st.session_state["ai_call_count"] == 0
    assert tracker.get_count() == 0


def test_malformed_json_does_not_increment_caps():
    st.session_state["ai_call_count"] = 0
    holdout_df = load_holdout()
    tracker = DailyQuotaTracker(daily_cap=300)

    factory, _ = _make_mock_client_factory(["{not valid json"])
    res = run_tryit_labelling(
        "Technician was late.",
        holdout_df,
        tracker=tracker,
        client_factory=factory,
        api_key="test-key",
        model_cache=ModelPreferenceCache(),
    )
    assert res["ok"] is False
    assert res["mode"] == "malformed"
    assert st.session_state["ai_call_count"] == 0
    assert tracker.get_count() == 0


def test_ask_data_strips_invalid_citations():
    st.session_state["ai_call_count"] = 0
    reviews_df = load_reviews()
    holdout_df = load_holdout()
    tracker = DailyQuotaTracker(daily_cap=300)

    examples = select_relevant_examples(reviews_df, "AC gas leak extra charges", limit=150)
    valid_id = examples[0]["evidence_id"]
    fake_id = "U99999"
    assert fake_id not in {e["evidence_id"] for e in examples}

    mock_answer = (
        f"Reviewers mention extra charges [{valid_id}, {fake_id}] in AC repairs."
    )
    factory, _ = _make_mock_client_factory([mock_answer])

    res = run_ask_data(
        "AC gas leak extra charges",
        reviews_df,
        holdout_df,
        tracker=tracker,
        client_factory=factory,
        api_key="test-key",
    )
    assert res["ok"] is True
    assert valid_id in res["data"]["answer"]
    assert fake_id not in res["data"]["answer"]


def test_gate_off_returns_fallback():
    st.session_state["ai_call_count"] = 0
    holdout_df = load_holdout().copy()
    holdout_df["repeat_signal"] = "Unclear or not about repeat use"
    tracker = DailyQuotaTracker(daily_cap=300)

    res = run_tryit_labelling(
        "Great service.",
        holdout_df,
        tracker=tracker,
        api_key="test-key",
    )
    assert res["ok"] is False
    assert res["mode"] == "fallback"
    assert res["reason"] == "gate_off"


def test_fallback_examples_reference_real_ids():
    reviews_df = load_reviews()
    valid_ids = set(reviews_df["evidence_id"].astype(str))

    tryit_fb = get_tryit_fallback_examples(reviews_df)
    assert len(tryit_fb) >= 2
    assert all(ex["evidence_id"] in valid_ids for ex in tryit_fb)

    ask_fb = get_ask_fallback_qa(reviews_df)
    for item in ask_fb["all_examples"]:
        assert all(eid in valid_ids for eid in item["cited_ids"])


def test_model_chain_falls_back_and_logs_redacted_warning(caplog):
    st.session_state["ai_call_count"] = 0
    holdout_df = load_holdout()
    tracker = DailyQuotaTracker(daily_cap=300)

    valid_json = json.dumps(
        [
            {
                "id": "TRY01",
                "category": "AC or appliance repair",
                "repeat_signal": "Will use again or used again",
                "main_reason": "Easy and convenient",
                "service_outcome": "Good",
                "issue_type": "None",
                "alternative": "None",
                "need_type": "Episodic and reactive",
                "redo_or_warranty": False,
                "relevant": True,
                "evidence": "Will book again",
            }
        ]
    )
    configs_seen = []

    class _MockModels:
        def generate_content(self, model, contents, config=None):
            configs_seen.append(config)
            if model == MODEL_CHAIN[0]:
                raise RuntimeError("404 model not found key=my-secret-api-key")
            return SimpleNamespace(text=valid_json)

    class _MockClient:
        def __init__(self):
            self.models = _MockModels()

    with caplog.at_level(logging.WARNING, logger="lib.ai_client"):
        res = run_tryit_labelling(
            "Great service. Will book again.",
            holdout_df,
            tracker=tracker,
            client_factory=lambda _: _MockClient(),
            api_key="my-secret-api-key",
        )

    assert res["ok"] is True
    assert res["model_used"] == MODEL_CHAIN[1]
    assert isinstance(configs_seen[0], types.GenerateContentConfig)
    assert "404 model not found" in caplog.text
    assert "[REDACTED]" in caplog.text
    assert "my-secret-api-key" not in caplog.text
    assert "gemini-2.5-flash-lite" in MODEL_CHAIN
    assert "gemini-2.5-flash" in MODEL_CHAIN


def test_preferred_model_cache_retry_cap_and_info_log(caplog):
    st.session_state["ai_call_count"] = 0
    holdout_df = load_holdout()
    tracker = DailyQuotaTracker(daily_cap=300)
    pref_cache = ModelPreferenceCache()

    client = _default_client_factory("dummy-key")
    assert client._api_client._http_options.timeout == AI_TIMEOUT_MS
    assert client._api_client._http_options.retry_options.attempts == 1

    valid_json = json.dumps(
        [
            {
                "id": "TRY01",
                "category": "AC or appliance repair",
                "repeat_signal": "Will use again or used again",
                "main_reason": "Easy and convenient",
                "service_outcome": "Good",
                "issue_type": "None",
                "alternative": "None",
                "need_type": "Episodic and reactive",
                "redo_or_warranty": False,
                "relevant": True,
                "evidence": "Will book again",
            }
        ]
    )
    calls = []
    target_model = MODEL_CHAIN[2]

    class _MockModels:
        def generate_content(self, model, contents, config=None):
            calls.append(model)
            if model != target_model:
                raise RuntimeError("404 unavailable")
            return SimpleNamespace(text=valid_json)

    class _MockClient:
        def __init__(self):
            self.models = _MockModels()

    with caplog.at_level(logging.INFO, logger="lib.ai_client"):
        res1 = run_tryit_labelling(
            "Great service. Will book again.",
            holdout_df,
            tracker=tracker,
            client_factory=lambda _: _MockClient(),
            api_key="test-key",
            model_cache=pref_cache,
        )
        first_call_count = len(calls)
        res2 = run_tryit_labelling(
            "Great service. Will book again.",
            holdout_df,
            tracker=tracker,
            client_factory=lambda _: _MockClient(),
            api_key="test-key",
            model_cache=pref_cache,
        )

    assert res1["ok"] is True
    assert res1["model_used"] == target_model
    assert first_call_count == 3
    assert res2["ok"] is True
    assert res2["model_used"] == target_model
    # Second call used preferred model immediately without re-failing earlier models
    assert len(calls) == first_call_count + 1
    assert calls[-1] == target_model
    assert f"AI call succeeded with {target_model} in " in caplog.text



