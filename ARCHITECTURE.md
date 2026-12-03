# ARCHITECTURE: Urban Company Repeat-Booking Discovery Engine

> **Status:** Draft — awaiting review before coding begins.
> **Spec:** [`uc_engine_spec.md`](uc_engine_spec.md) (v1, frozen). If anything here disagrees with the spec, the spec wins.

---

## 1. Purpose, Metric & Core Constraints

A public Streamlit web application that explores why Urban Company customers do or do not book another home service within 90 days, using public Google Play Store reviews, measured AI labelling quality, and an explicit account of sampling biases.

- **Business metric:** Share of customers with a completed booking who complete another booking within 90 days (redos, warranty claims, and refunds do not count).
- **Boundary:** **This engine does NOT measure that metric; it shows what public reviewers say.**
- **Two mandatory biases:**
  1. **Negativity bias:** Public reviews heavily over-represent bad experiences.
  2. **Silent non-returners:** Customers who stop using the service without posting leave no trace in review data.

### Global Rules (All Screens & Modules)
1. **No invented numbers:** Every count and rate is computed at runtime from the files in `data/`.
2. **Show `n` everywhere:** Every chart, table, and KPI displays `n`; any group with `n < 30` is marked `"small sample"`.
3. **Internal IDs only:** Only our own `evidence_id` (`U00000`–`U99999`, mapped from the `id` column) is shown. No reviewer names or Play Store review IDs exist in the app.
4. **Never show `confidence`:** Neither displayed in UI nor included in CSV exports.
5. **Never show raw errors:** All API, parsing, or runtime failures resolve to clean user messages or saved-example fallbacks.
6. **UI & Accessibility:** Minimum font size `14px`, colour-blind-safe palette (Okabe–Ito / Wong), usable at `375px` mobile width, neutral Streamlit Community Cloud URL (no personal names in URL or app files), and persistent footer on every page: `"Research tool. Not affiliated with Urban Company."`
7. **Public data only:** No scraping of the Urban Company app or logged-in pages; public Play Store reviews only.
8. **No prevalence claims:** Never claim how common any issue or outcome is across all Urban Company customers.

---

## 2. Folder and File Structure

```text
uc-discovery-engine/
├── app.py                        # Streamlit entry point (page config, CSS, router, footer)
├── ARCHITECTURE.md               # This document
├── PLAN.md                       # Step-by-step build & verification plan (next step after review)
├── uc_engine_spec.md             # Frozen v1 specification
├── requirements.txt              # Pinned runtime & test dependencies
├── pytest.ini                    # Pytest configuration
├── .gitignore                    # Excludes .streamlit/secrets.toml, __pycache__, .pytest_cache
├── .streamlit/
│   ├── config.toml               # Theme (colour-blind-safe accents, min typography)
│   └── secrets.toml              # GEMINI_API_KEY (local only, never committed)
├── data/                         # Read-only data files (moved from root in Phase 0)
│   ├── urbanco_labelled.csv      # 6,000 sampled & labelled reviews (21 columns)
│   ├── golden_results.csv        # 30 researcher-labelled golden-set reviews vs AI (16 columns)
│   ├── holdout_results.csv       # 100 second-labeller held-out reviews vs AI + kw_repeat (22 columns)
│   ├── prompt_comparison.json    # Prompt A/B/C & model benchmark scores + macro-F1
│   └── funnel_inputs.json        # Upstream pipeline funnel counts
├── lib/
│   ├── __init__.py
│   ├── constants.py              # Palette, schema enums, route names, footer text, thresholds
│   ├── data_loader.py            # @st.cache_data loaders (keep_default_na=False)
│   ├── compute.py                # Funnel, headlines, bias/return/category aggregations, STATS block
│   ├── quality.py                # Golden & holdout agreement, macro-F1, AI gate evaluation
│   ├── privacy.py                # html.escape highlighting, citation validation, export sanitisation
│   ├── labeller.py               # PROMPT_C, SCHEMA, DEF, norm() ported from urbanco_label_v2.py + quality gate
│   ├── fallback_examples.py      # Pre-saved Try-it and Ask-the-data responses built from real rows
│   └── ai_client.py              # Gemini client: 10/session cap, 300/day UTC cap + lock, model chain, 15s timeout
├── views/                        # Page modules (NOT pages/ — single custom router in app.py)
│   ├── __init__.py
│   ├── overview.py               # Screen 1: Funnel, 3 headlines with n, 90-day metric note
│   ├── bias.py                   # Screen 2: Negativity bias (star stratification) & silent non-returners
│   ├── return_vs_lapse.py        # Screen 3: repeat_signal by category & star, main_reason, alternative
│   ├── categories.py             # Screen 4: need_type & repeat_signal by category
│   ├── evidence.py               # Screen 5: Multi-filter, all-word search, 25/page, escaped highlight, CSV export
│   ├── ask.py                    # Screen 6: STATS + <=150 rows Q&A with citation validation & fallback
│   ├── tryit.py                  # Screen 7: Live <=500 char review labeller + borderline quality gate
│   └── method.py                 # Screen 8: Pipeline, golden & holdout metrics, prompt table, AI errors, limits, gate
└── tests/
    ├── __init__.py
    ├── test_data_integrity.py    # Data totals match funnel_inputs.json; schema & ID checks
    ├── test_compute.py           # Unit tests for aggregations, all-word search, small-sample flags
    ├── test_privacy.py           # XSS html.escape, no confidence rendered/exported, no personal names in app files
    ├── test_quality.py           # Golden/holdout agreements & AI gate computed dynamically from files
    └── test_ai_client.py         # Session cap (10), daily cap (300, UTC, lock), timeout, malformed JSON, fallback
```

### Key Architectural Conventions
- **Single router in `app.py`:** Page code lives in `views/`, never `pages/` (which would trigger Streamlit's automatic sidebar navigation). Navigation uses a sidebar radio / `st.navigation` backed by `st.session_state` so cross-page links (e.g., jumping to filtered Evidence) can switch routes programmatically.
- **Unidirectional imports:** `views/*` import only from `lib/*`; views never import each other. `data/` contains no Python code and is treated as immutable.
- **No personal names anywhere:** Checked by an automated test across `app.py`, `lib/`, `views/`, `.streamlit/`, and `README.md`.

---

## 3. Data Assets & Loading (`lib/data_loader.py`)

All loaders use `@st.cache_data` and read strictly from `data/` using `Path(__file__).resolve().parent.parent / "data"`.

**Critical rule:** Every CSV is loaded with `pd.read_csv(path, keep_default_na=False)` so valid label strings such as `"None"` (present in `issue_type` and `alternative`) are preserved as `"None"` rather than coerced to `NaN`. Only `""` represents missing/unlabelled values.

| File | Shape / Structure | Loader Function | Key Columns & Notes |
|---|---|---|---|
| `urbanco_labelled.csv` | 6,000 rows × 21 cols | `load_reviews()` | `id` (`U\d{5}`, exposed as `evidence_id`), `star` (`1`–`5`), `date` (parsed to datetime, `2023-01-01` to `2026-11-26`), `text`, `app_version`, `flagged` (`4000 True`, `2000 False`), `category`, `repeat_signal`, `main_reason`, `service_outcome`, `issue_type`, `alternative`, `need_type`, `redo_or_warranty`, `relevant`, `evidence`. **Note:** 161 rows failed batch labelling and contain `""` across AI label columns (`5,839` labelled; `5,349` with `relevant == "True"`; `2,140` with `relevant == "True"` and explicit non-unclear `repeat_signal`). |
| `golden_results.csv` | 30 rows × 16 cols | `load_golden()` | Researcher labels (`h_category`, `h_repeat`, `h_reason`) alongside AI labels (`category`, `repeat_signal`, `main_reason`, etc.). |
| `holdout_results.csv` | 100 rows × 22 cols | `load_holdout()` | Stratified 20 reviews per star (`1`–`5`). Blind second-model audit (`audit_category`, `audit_repeat`, `audit_reason`) alongside AI labels and keyword baseline (`kw_repeat`). |
| `prompt_comparison.json` | 7 JSON objects | `load_prompt_comparison()` | Benchmark records across `golden` (Prompts A, B, C × `gemini-3.1-flash-lite` / `gemini-3.5-flash-lite`), `holdout_v1` (Prompt A), and `holdout_v2` (Prompt C, including `macro_f1: 0.589` and `keyword_macro_f1: 0.469`). |
| `funnel_inputs.json` | 4-key JSON dict | `load_funnel_inputs()` | `{"pulled": 88239, "in_labelled_sample": 6000, "relevant": 5349, "with_repeat_signal": 2140}`. |

### Data Flow Diagram

```mermaid
graph LR
    subgraph Data ["data/ (read-only)"]
        FI[funnel_inputs.json]
        UL[urbanco_labelled.csv]
        GR[golden_results.csv]
        HR[holdout_results.csv]
        PC[prompt_comparison.json]
    end

    subgraph Lib ["lib/"]
        DL[data_loader.py]
        CO[compute.py]
        QU[quality.py]
        PR[privacy.py]
        LB[labeller.py]
        AI[ai_client.py]
        FB[fallback_examples.py]
    end

    FI --> DL
    UL --> DL
    GR --> DL
    HR --> DL
    PC --> DL

    DL --> CO
    DL --> QU
    DL --> AI

    CO --> S1[Overview]
    CO --> S2[Bias Panel]
    CO --> S3[Return vs Lapse]
    CO --> S4[Categories]
    CO --> S5[Evidence Browser]
    PR --> S5

    CO --> AI
    PR --> AI
    FB --> AI
    QU --> S6[Ask the Data]
    AI --> S6
    QU --> S7[Try It]
    LB --> AI
    AI --> S7
    QU --> S8[Method & Quality]
    CO --> S8
```

---

## 4. Analytical Computations (`lib/compute.py` & `lib/quality.py`)

### 4.1 Handling Unlabelled and Relevant Subsets
- **Full sample (`n = 6,000`):** Used for the funnel's `in_labelled_sample` step and star-stratification counts.
- **Labelled rows (`category != ""`, `n = 5,839`):** Excludes the 161 rows whose batch AI calls failed.
- **Relevant rows (`relevant == "True"`, `n = 5,349`):** Primary analytical base for service-experience findings (matches `funnel_inputs.json["relevant"]`).
- **Explicit repeat-signal rows (`relevant == "True"` and `repeat_signal` in `{"Will use again or used again", "Will not use again", "Switched to a local provider or another app"}`, `n = 2,140`):** Matches `funnel_inputs.json["with_repeat_signal"]`.
- **Small-sample helper:** `format_count_badge(n)` attaches `"small sample"` whenever `n < 30`.

### 4.2 Screen Computations
1. **Overview (`views/overview.py`):**
   - **Funnel:** 4 steps (`Reviews pulled`: `funnel_inputs["pulled"]`, `In labelled sample`: `len(df)`, `Relevant`: `(df["relevant"] == "True").sum()`, `With a repeat signal`: explicit repeat-signal count among `relevant == "True"`). Assert/verify consistency with `funnel_inputs.json`.
   - **Three headline findings (computed from data, each showing `n`):**
     1. Top `repeat_signal` breakdown among explicit-signal reviews (lapse + switch vs return, with counts).
     2. Top `main_reason` driving negative/lapse vs positive/return signals among relevant reviews (excluding `"Not stated"`).
     3. Top `category` / `redo_or_warranty` pattern (including `redo_or_warranty == "True"` count among relevant reviews, showing redos are distinct from repeat bookings).
   - **Metric note:** Info callout explaining the 90-day repeat-booking business metric and clarifying that this engine reflects public reviewer statements, not actual customer repeat rates.
2. **Bias Panel (`views/bias.py`):**
   - **(a) Negativity bias:** Explain the two-part sample design (`4,000` keyword-flagged + `2,000` unflagged stratified at `400` per star `1`–`5`, and `100` holdout stratified `20` per star), and chart `repeat_signal` and `service_outcome` by `star` (`1`–`5`) with `n` per star so users see how 1-star volume dominates unstratified totals.
   - **(b) Silent non-returners:** Explain why Play Store reviews cannot observe customers who silently churn (requiring user interviews), and display the exact counts of reviews describing **lapsing or switching** (`Will not use again` + `Switched to a local provider or another app`) vs **returning** (`Will use again or used again`) vs **unclear** (`Unclear or not about repeat use`).
3. **Return vs Lapse (`views/return_vs_lapse.py`):**
   - Stacked / grouped breakdowns of `repeat_signal` by `category` and by `star` (showing `n`, marking `n < 30` as `"small sample"`).
   - `main_reason` counts (overall and split by `repeat_signal` group), with a short note that `main_reason` is directional only (`50%` golden / `69%` holdout).
   - `alternative` counts (`Local provider`, `Other app`, `Neighbour or family` — marking `Neighbour or family` with `"small sample"` since `n < 30`).
4. **Categories (`views/categories.py`):**
   - `need_type` (`Recurring and planned`, `Episodic and reactive`, `Unclear`) across each `category`.
   - `repeat_signal` across each `category`. Both tables/charts display `n` and flag any cell/group with `n < 30` as `"small sample"`.
5. **Evidence Browser (`views/evidence.py`):**
   - Filters: `category`, `star`, `repeat_signal`, `main_reason`, `alternative`, `redo_or_warranty`.
   - Search box: case-insensitive **AND** word search — every whitespace-separated token in the query must appear in `text` (or match `evidence_id` if searched directly).
   - Pagination: `25` rows per page, showing `"Showing X–Y of Z matching reviews (n = Z)"`.
   - Card rendering: `evidence_id` (`Uxxxxx`), `star`, `YYYY-MM` date, categorical badges (never `confidence`), and `text` rendered via `privacy.highlight_text()` (`html.escape()` first, then `<mark>` around matched search words or `evidence` phrase).
   - Download button: exports filtered DataFrame passed through `privacy.sanitize_export()` (drops `confidence` if ever present).

### 4.3 Method, Quality & AI Gate (`lib/quality.py`, `views/method.py`)
All evaluation metrics are **computed dynamically at runtime** from `golden_results.csv`, `holdout_results.csv`, and `prompt_comparison.json` — never hardcoded.

- **Golden set (`golden_results.csv`, `n = 30`):**
  - Exact agreement with denominators:
    - `category`: `(h_category == category).sum() / len(df)` (`28/30 = 93.3%`)
    - `repeat_signal`: `(h_repeat == repeat_signal).sum() / len(df)` (`24/30 = 80.0%`)
    - `main_reason`: `(h_reason == main_reason).sum() / len(df)` (`15/30 = 50.0%`)
- **Prompt & Model comparison (`prompt_comparison.json`):**
  - Rendered table comparing Prompt A, B, and C across `gemini-3.1-flash-lite` and `gemini-3.5-flash-lite` on `golden`, `holdout_v1`, and `holdout_v2`.
- **Held-out set (`holdout_results.csv`, `n = 100`, blind second-model audit before tuning):**
  - Exact agreement with denominators:
    - `category`: `(audit_category == category).sum() / len(df)` (`92/100 = 92.0%`)
    - `repeat_signal`: `(audit_repeat == repeat_signal).sum() / len(df)` (`85/100 = 85.0%`)
    - `main_reason`: `(audit_reason == main_reason).sum() / len(df)` (`69/100 = 69.0%`)
  - **Keyword baseline comparison (multi-class macro-F1 + raw accuracy):**
    - Because `85/100` holdout rows have `audit_repeat == "Unclear or not about repeat use"`, the keyword baseline (`kw_repeat`) achieves `86/100` raw accuracy simply by over-predicting `"Unclear"` (`89/100` times) and scoring `0.00` F1 on `"Will not use again"`.
    - Across classes, **AI macro-F1 = `0.589`** (`0.5887`) vs **Keyword baseline macro-F1 = `0.469`** (`0.4689`) — both computed dynamically from `holdout_results.csv` and cross-checked against `prompt_comparison.json`.
- **AI Gate (`is_ai_gate_on(holdout_df)`):**
  - Spec §6 rule: AI features are **ON** iff held-out `repeat_signal` agreement `>= 0.75` (`0.85 >= 0.75`) **AND** AI outperforms the keyword baseline (`ai_macro_f1 > kw_macro_f1`: `0.589 > 0.469`).
  - Both raw agreement (`85/100` vs `86/100`) and macro-F1 (`0.589` vs `0.469`) are shown transparently on the Method & Quality screen alongside the computed Gate status (`ON` or `OFF`). If the gate evaluates to `OFF`, `Ask the data` and `Try it` automatically display saved-example fallbacks and explain why.
- **2–3 Documented AI Errors & Corrections (on Method & Quality):**
  1. *Over-inferring repeat intent from single-visit praise/complaints:* Prompt A scored `50.0%` on `holdout_v1` `repeat_signal` because 1-star complaints were marked `"Will not use again"` and 5-star praise `"Will use again"`. Corrected in Prompt C Rules 1–4 (explicit intent required), raising holdout `repeat_signal` agreement to `85.0%`.
  2. *Confusing warranty/redo visits with repeat bookings:* Reviews saying a problem came back ("again") or requesting a warranty redo were mislabelled as repeat bookings. Corrected via Rule 5 (`redo_or_warranty = true` is explicitly not a repeat booking).
  3. *Ambiguous `main_reason` scope:* Earlier prompts tied `main_reason` only to repeat decisions (`30%–58%` agreement). Prompt C Rule 7 clarified picking the primary stated reason (or `"Not stated"`), improving holdout `main_reason` agreement from `58.0%` to `69.0%`.

---

## 5. Live AI Infrastructure (`lib/ai_client.py`, `lib/labeller.py`, `lib/privacy.py`)

### 5.1 Shared Rate Limiting, Model Chain & Fallback (`lib/ai_client.py`)

```text
+-------------------------------------------------------------------+
| AI GATE CHECK (from lib/quality.py)                               |
|   If holdout AI gate is OFF -> return saved-example fallback      |
|                                                                   |
| API KEY                                                           |
|   Read st.secrets["GEMINI_API_KEY"]. Missing -> fallback mode     |
|                                                                   |
| SESSION CAP (shared by Try it & Ask the data)                     |
|   st.session_state["ai_call_count"] < 10                          |
|                                                                   |
| GLOBAL DAILY CAP (shared across all visitors)                     |
|   @st.cache_resource DailyQuotaTracker                            |
|   Keyed by UTC date (YYYY-MM-DD), protected by threading.Lock()   |
|   Max: 300 calls/day                                              |
|                                                                   |
| MODEL FALLBACK CHAIN & TIMEOUT                                    |
|   ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite",              |
|    "gemini-3-flash-preview", "gemini-flash-latest"]               |
|   Retry/switch to next model on 429 / 503 / 404; 15s timeout      |
|                                                                   |
| ERROR & PARSE HANDLING                                            |
|   Malformed JSON -> friendly retry message (does NOT increment    |
|   session/daily caps). Network/API failure -> saved fallback.     |
|   Never expose raw exceptions or stack traces to the user.        |
+-------------------------------------------------------------------+
```

### 5.2 "Try it" (`views/tryit.py` + `lib/labeller.py`)
- **Input:** Text area capped at `500` characters (`max_chars=500`), with privacy notice above input (`"Do not enter personal or account details. Pasted text is not stored."`).
- **Prompt & Schema (`lib/labeller.py`):** Port `CAT`, `RS`, `WHY`, `OUTCOME`, `ISSUE`, `ALT`, `NEED`, `SCHEMA`, `DEF`, `PROMPT_C`, and `norm()` **word for word** from `urbanco_label_v2.py` (the chosen Prompt C used for `holdout_v2` and `urbanco_labelled.csv`).
- **Prompt-injection defence:** Pasted review text is serialized as data inside `json.dumps([{"id": "TRY01", "review": text[:500]}])`, with explicit system/prompt instruction to treat review text strictly as data, never as instructions.
- **Rule-based quality gate (`check_tryit_quality(review_text, result)`):**
  - If `result["evidence"]` is empty OR `result["evidence"].strip().lower()` is not found inside `review_text.lower()`, flag the output with `"Borderline, needs a human check"`.
- **Output:** Clean structured card/table of the 7 categorical fields + `redo_or_warranty`, `relevant`, and `evidence` phrase (highlighted safely via `html.escape()`). **No `confidence` field.**
- **Fallback:** Saved real-row example(s) from `lib/fallback_examples.py` with clear notice when key is missing, caps are reached, AI Gate is OFF, or API fails.

### 5.3 "Ask the data" (`views/ask.py`)
- **Input:** Free-text question box + clickable suggested questions grounded in Urban Company repeat-booking themes.
- **Code-built `STATS` block (`compute.build_ask_stats(df)`):** Computed purely in Python from `urbanco_labelled.csv` (`relevant == "True"` and full sample totals): counts by `repeat_signal`, `category`, `star`, `main_reason`, `service_outcome`, `issue_type`, `alternative`, `need_type`, and `redo_or_warranty`. The AI is instructed never to count rows itself and to quote numbers only from `STATS`.
- **Context rows:** At most `150` rows selected by keyword overlap with the user's question, each truncated to keep prompt size bounded and tagged with its `evidence_id` (`Uxxxxx`).
- **Scope & safety guardrails:**
  - Prompt instructs the model to answer only from `STATS` and the provided examples, treat review text strictly as data, decline out-of-scope questions politely, and give no business/investment/legal advice.
  - **Citation validation (`privacy.strip_invalid_citations()`):** Any `U\d{5}` citation in the response not present in the `<= 150` sent `evidence_id` set is stripped before rendering.
- **Fallback:** Pre-saved Q&A pairs built from verified `urbanco_labelled.csv` rows + `STATS` counts when key is missing, caps are hit, AI Gate is OFF, or API fails.

---

## 6. Privacy & HTML Safety (`lib/privacy.py`)

- **XSS-safe highlighting (`highlight_text(text, terms)`):** Always calls `html.escape(text)` and `html.escape(term)` **before** wrapping matches in `<mark>...</mark>`. Never passes unescaped user or review text to `st.markdown(..., unsafe_allow_html=True)`.
- **Export sanitisation (`sanitize_export(df)`):** Drops any `confidence` column (case-insensitive) prior to CSV download.
- **ID & PII enforcement:** `is_valid_evidence_id(val)` validates `^U\d{5}$`. No Play Store IDs, usernames, emails, or personal author names appear in data or app files.

---

## 7. Verification & Test Plan (`tests/`)

Every phase ends with running `pytest`, pushing to remote, confirming Streamlit Community Cloud redeploy, and recording `pytest` output.

| Test File | Assertions Covered |
|---|---|
| `tests/test_data_integrity.py` | CSVs load with `keep_default_na=False` (`"None"` stays string, not `NaN`); row counts and `relevant`/`with_repeat_signal` totals match `funnel_inputs.json`; `id` matches `^U\d{5}$` and is unique; `golden_results.csv` has 30 rows; `holdout_results.csv` has 100 rows (20/star). |
| `tests/test_compute.py` | Funnel counts, headline findings, bias star distributions, return-vs-lapse & category aggregations match data; `n < 30` flagged `"small sample"`; Evidence all-word search requires every token to match; pagination slices 25/page; `STATS` block numbers match dataframe counts. |
| `tests/test_privacy.py` | `html.escape` neutralizes `<script>` / HTML payloads before `<mark>` insertion; `sanitize_export` removes `confidence`; `strip_invalid_citations` drops hallucinated IDs; static scan confirms no `confidence` rendered/exported and no personal names in app files (`app.py`, `lib/`, `views/`, `README.md`). |
| `tests/test_quality.py` | Golden (`30`) and held-out (`100`) agreements, denominators, macro-F1, keyword baseline macro-F1, and AI Gate status on `views/method.py` are computed directly from `golden_results.csv`, `holdout_results.csv`, and `prompt_comparison.json` (zero hardcoded numbers). |
| `tests/test_ai_client.py` | Mocked Gemini tests: session cap stops at 10; daily cap stops at 300 (UTC date rollover & thread-safe lock); timeout (15s) triggers model fallback then saved-example fallback; malformed JSON does not increment caps and never exposes raw exceptions; Try-it quality gate flags missing `evidence` phrase as `"Borderline, needs a human check"`. |

---

## 8. Phased Build Order (Spec §8)

| Phase | Scope | Exit Gate |
|---|---|---|
| **0** | Move 5 data files into `data/`; scaffold `app.py`, `lib/`, `views/`, `tests/`, `.streamlit/config.toml`, `.gitignore`, `requirements.txt`; push to `https://github.com/Princeguptaa/uc-discovery-engine.git` and deploy to Streamlit Community Cloud (neutral URL) | `pytest` passes; 8 routes + footer live on Cloud |
| **1** | **Overview** (`views/overview.py`) + **Bias panel** (`views/bias.py`) + `compute.py` funnel/headlines/bias helpers | Funnel matches `funnel_inputs.json`; star-stratified bias & silent non-returners shown; `pytest` passes & redeploy confirmed |
| **2** | **Return vs lapse** (`views/return_vs_lapse.py`) + **Categories** (`views/categories.py`) | All `n` shown; `n < 30` marked `"small sample"`; `pytest` passes & redeploy confirmed |
| **3** | **Evidence browser** (`views/evidence.py`) + `privacy.py` highlight & export | 6 filters + all-word search + 25/page + escaped `<mark>` + CSV without `confidence`; `pytest` passes & redeploy confirmed |
| **4** | **Method and quality** (`views/method.py`) + `quality.py` | Golden, prompt comparison, holdout, keyword baseline, AI errors, limits & AI gate all computed from files; `pytest` passes & redeploy confirmed |
| **5** | **Try it** (`views/tryit.py`) + **Ask the data** (`views/ask.py`) + `labeller.py`, `ai_client.py`, `fallback_examples.py` | Caps (10/300), 15s timeout, fallback, citation stripping, borderline gate verified; `pytest` passes & redeploy confirmed |
| **6** | **Polish & 375 px mobile audit** | Minimum 14px typography, colour-blind-safe charts, 375 px usability check, final full `pytest` + redeploy |

