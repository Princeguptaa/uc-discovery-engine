# Implementation Plan: Urban Company Repeat-Booking Discovery Engine

> **Spec:** [`uc_engine_spec.md`](uc_engine_spec.md) (v1, frozen)  
> **Architecture:** [`ARCHITECTURE.md`](ARCHITECTURE.md)  
> **Status:** Draft — awaiting review before Phase 0 coding begins.

---

## 1. Execution Workflow & Rules

Per [`uc_engine_spec.md`](uc_engine_spec.md) §1 and §8, work proceeds strictly in the 7 phases below (Phases 0–6). **No features outside the spec** are added.

**Mandatory end-of-phase loop (Phases 0–6):**
1. Implement only the current phase's scope.
2. Run `pytest` and confirm all tests pass with zero skipped/relaxed assertions.
3. Commit and push to the neutral GitHub repository.
4. Confirm the Streamlit Community Cloud redeploy succeeds and loads cleanly.
5. Report the `pytest` output and redeploy status before moving on or pausing at review checkpoints.

**Core engineering invariants across all phases:**
- **Read-only `data/`:** All 5 data files live strictly in `data/` (no root fallback). All CSVs load via `pd.read_csv(..., keep_default_na=False)` so `"None"` stays `"None"`.
- **Single router in `app.py`:** Views live in `views/` (never `pages/`), driven by `st.sidebar.radio` / `st.navigation` (never `st.tabs`).
- **No invented or hardcoded numbers:** Funnel totals, counts, rates, golden/holdout agreements, and macro-F1 values are computed from `data/` files at runtime. Reference oracle values live only in `tests/`.
- **Show `n` everywhere:** Mark any group with `n < 30` as `"small sample"`.
- **Privacy & safety:** Only internal `evidence_id` (`U00000`–`U99999`, from `id`) is shown; no Play Store IDs, reviewer names, or personal names in app files; never show or export `confidence`; never show raw exceptions; escape all review/search text with `html.escape()` before inserting `<mark>` tags.
- **UI constraints:** Minimum `14px` font, colour-blind-safe palette (Okabe–Ito / Wong), usable at `375px` phone width, and persistent footer on every screen: `"Research tool. Not affiliated with Urban Company."`

---

## 2. Phase-by-Phase Plan

### Phase 0: Skeleton, Data Relocation, Router, Initial Tests & Cloud Deploy

- **Phase 0:** Move the 5 data files into `data/`, scaffold `app.py`, `lib/`, `views/`, `tests/`, `.streamlit/config.toml`, `.gitignore`, `requirements.txt`; push to `https://github.com/Princeguptaa/uc-discovery-engine.git`, and deploy to Streamlit Community Cloud early.

**Files to Create / Move:**
- Move from root to `data/`:
  - `data/urbanco_labelled.csv`
  - `data/golden_results.csv`
  - `data/holdout_results.csv`
  - `data/prompt_comparison.json`
  - `data/funnel_inputs.json`
- `requirements.txt` (`streamlit`, `pandas`, `plotly`, `google-genai`, `pytest`)
- `pytest.ini`
- `.gitignore` (exclude `.streamlit/secrets.toml`, `__pycache__/`, `.pytest_cache/`, `.venv/`)
- `.streamlit/config.toml` (colour-blind-safe theme + base typography)
- `lib/__init__.py`
- `lib/constants.py` (Okabe–Ito palette, schema value lists, small-sample threshold `30`, footer text, route labels)
- `lib/data_loader.py` (`@st.cache_data` loaders using `keep_default_na=False` and `data/` path only; exposes `evidence_id` alias from `id`; parses `date` as datetime)
- `lib/privacy.py` (`highlight_text()` with `html.escape()`, `sanitize_export()` removing `confidence`, `is_valid_evidence_id()`, `strip_invalid_citations()`)
- `views/__init__.py` + placeholder modules: `overview.py`, `bias.py`, `return_vs_lapse.py`, `categories.py`, `evidence.py`, `ask.py`, `tryit.py`, `method.py`
- `app.py` (`st.set_page_config`, `14px+` base CSS, single sidebar router across the 8 views, universal footer)
- `tests/__init__.py`, `tests/test_data_integrity.py`, `tests/test_privacy.py`

**Tasks:**
1. Create `data/` and relocate the 5 data files out of repo root so only `data/` holds runtime datasets.
2. Implement `lib/constants.py`, `lib/data_loader.py`, and `lib/privacy.py`.
3. Build `app.py` with the single router and footer `"Research tool. Not affiliated with Urban Company."`, plus minimal placeholder renderers in `views/*.py`.
4. Write `tests/test_data_integrity.py` (verifying `keep_default_na=False` preserves `"None"`, row counts match `funnel_inputs.json`, `id` matches `^U\d{5}$` and is unique, `golden_results.csv` = 30 rows, `holdout_results.csv` = 100 rows / 20 per star) and `tests/test_privacy.py` (XSS escaping, `confidence` export stripping, static scan for no `confidence` rendering and no personal names in app files).
5. Initialize git (`git init`), add remote `https://github.com/Princeguptaa/uc-discovery-engine.git`, push `main`, deploy to Streamlit Community Cloud (neutral URL), and verify the live URL loads all 8 placeholder pages with the footer.

**Tests & Verification:**
- Run `pytest` (`test_data_integrity.py`, `test_privacy.py`).
- Run `streamlit run app.py --server.headless=true` locally to verify zero startup errors.
- Push, confirm Streamlit Community Cloud deploy, and capture `pytest` output.

**Done-Check:**
- `pytest` passes 100%.
- Data files exist only in `data/`.
- Deployed neutral Cloud URL opens with all 8 routes and the footer visible.

---

### Phase 1: Overview & Bias Panel

**Objective:** Build the first two analytical screens (`views/overview.py` and `views/bias.py`) powered by runtime computations in `lib/compute.py`.

**Files to Create / Modify:**
- `lib/compute.py` (add `compute_funnel()`, `compute_overview_headlines()`, `compute_bias_breakdown()`, `format_count_badge()` with `n < 30` `"small sample"` rule)
- `views/overview.py`
- `views/bias.py`
- `tests/test_compute.py` (add funnel, headline, and bias unit tests)

**Tasks:**
1. **`lib/compute.py` (Phase 1 helpers):**
   - `compute_funnel(reviews_df, funnel_inputs)`: returns the 4 funnel steps (`pulled` = 88,239, `in_labelled_sample` = `len(reviews_df)`, `relevant` = `(relevant == "True").sum()`, `with_repeat_signal` = `relevant == "True"` with explicit `repeat_signal`) and verifies alignment with `funnel_inputs.json`.
   - `compute_overview_headlines(reviews_df)`: computes 3 data-driven headline findings from `relevant == "True"` (explicit lapse/switch vs return counts; top `main_reason` excluding `"Not stated"`; top `category` and `redo_or_warranty == "True"` distinction), each carrying its `n`.
   - `compute_bias_breakdown(reviews_df)`: computes (a) star-rating distribution split by `flagged` (`True` vs `False` stratified 400/star) plus `repeat_signal` and `service_outcome` by `star` (`1`–`5`), and (b) lapse/switch (`Will not use again` + `Switched to a local provider or another app`) vs return (`Will use again or used again`) vs `Unclear or not about repeat use`.
2. **`views/overview.py`:**
   - Render the 4-step funnel chart/metrics with `n` at every step.
   - Render the 3 headline finding cards with `n` (and `"small sample"` if `n < 30`).
   - Render the 90-day business metric callout explicitly stating that this engine does **not** measure the 90-day repeat-booking metric (it reflects what public Play Store reviewers say).
3. **`views/bias.py`:**
   - **(a) Negativity bias:** Explain star stratification (`4,000` flagged + `2,000` unflagged at `400`/star) and display `repeat_signal` and `service_outcome` broken down by `star` (`1`–`5`) with `n`.
   - **(b) Silent non-returners:** Explain why reviews cannot observe silent churn (requiring customer interviews), and display exact counts of lapsing/switching vs returning vs unclear reviews.

**Tests & Verification:**
- Run `pytest` (`test_data_integrity.py`, `test_compute.py`, `test_privacy.py`).
- Push to GitHub, confirm Streamlit Community Cloud redeploy, and share `pytest` output.

**Done-Check:**
- Overview funnel matches `funnel_inputs.json`; 3 headlines show exact `n`; metric note is prominent.
- Bias panel clearly explains both biases with star-stratified and lapse/return counts from data.

---

### Phase 2: Return vs Lapse & Categories

**Objective:** Build `views/return_vs_lapse.py` and `views/categories.py` with colour-blind-safe charts, explicit `n` labels, and `"small sample"` flags wherever `n < 30`.

**Files to Modify:**
- `lib/compute.py` (add `compute_repeat_by_category()`, `compute_repeat_by_star()`, `compute_main_reasons()`, `compute_alternatives()`, `compute_need_type_by_category()`)
- `views/return_vs_lapse.py`
- `views/categories.py`
- `tests/test_compute.py` (add Phase 2 tests)

**Tasks:**
1. **`lib/compute.py` (Phase 2 helpers):**
   - Compute `repeat_signal` cross-tabulated by `category` and by `star` on `relevant == "True"` rows, attaching `n` and `small_sample = (n < 30)`.
   - Compute `main_reason` counts (overall and by `repeat_signal` group).
   - Compute `alternative` counts (`Local provider`, `Other app`, `Neighbour or family`, plus `None` context), marking `Neighbour or family` (`n < 30`) as `"small sample"`.
   - Compute `need_type` (`Recurring and planned`, `Episodic and reactive`, `Unclear`) and `repeat_signal` by `category`.
2. **`views/return_vs_lapse.py`:**
   - Render `repeat_signal` by `category` and `repeat_signal` by `star` charts/tables with `n` and `"small sample"` annotations.
   - Render `main_reason` count chart/table, plus a short note that `main_reason` is directional only (50% golden / 69% holdout).
   - Render `alternative` breakdown (`Local provider`, `Neighbour or family`, `Other app`) with `n` and `"small sample"` badge on `n < 30`.
3. **`views/categories.py`:**
   - Render `need_type` (recurring vs episodic) by `category` and `repeat_signal` by `category`, showing `n` on every bar/row and flagging `n < 30` as `"small sample"`.

**Tests & Verification:**
- Run `pytest`.
- Push to GitHub, confirm Streamlit Community Cloud redeploy, and share `pytest` output.

**Done-Check:**
- All charts use the colour-blind-safe palette, display `n`, and mark every group with `n < 30` as `"small sample"`.

---

### Phase 3: Evidence Browser

**Objective:** Build the interactive `views/evidence.py` browser with all 6 filters, all-word text search, 25-row pagination, XSS-safe `<mark>` highlighting, and `confidence`-free CSV download.

**Files to Modify:**
- `lib/compute.py` (add `filter_evidence()` with 6 filters + case-insensitive all-word AND search + pagination helper)
- `views/evidence.py`
- `tests/test_compute.py` (test multi-filter combinations, all-word search logic, pagination slicing)
- `tests/test_privacy.py` (test `highlight_text()` with HTML/XSS payloads + `<mark>` insertion, verify exported CSV omits `confidence`)

**Tasks:**
1. **`lib/compute.py` (`filter_evidence`):**
   - Filter on: `category`, `star`, `repeat_signal`, `main_reason`, `alternative`, and `redo_or_warranty` flag.
   - Text search: split query on whitespace; every token must match case-insensitively in `text` (or match exact `evidence_id` `U\d{5}`).
2. **`views/evidence.py`:**
   - Filter controls + search input; reset page index to `1` when filters/search change.
   - Show total matching count (`n = ...`) and `"small sample"` notice if `n < 30`.
   - Paginate at `25` reviews per page (`Prev` / `Next` / page selector).
   - Render each review card with `evidence_id` (`Uxxxxx`), `star`, `YYYY-MM`, labels (`category`, `repeat_signal`, `main_reason`, `service_outcome`, `issue_type`, `alternative`, `need_type`, `redo_or_warranty`), and `text` highlighted via `privacy.highlight_text()` (`html.escape()` first, then `<mark>` on search words or `evidence` phrase). Never render `confidence`.
   - Provide `st.download_button` exporting the filtered rows passed through `privacy.sanitize_export()`.

**Tests & Verification:**
- Run `pytest`.
- Push to GitHub, confirm Streamlit Community Cloud redeploy, and share `pytest` output.

**Done-Check:**
- All 6 filters and all-word search work accurately.
- `<script>` payloads in review text or search terms are escaped before `<mark>` rendering.
- Downloaded CSV contains `evidence_id` and labels, and never contains `confidence` or Play Store IDs.

---

### Phase 4: Method and Quality

**Objective:** Implement `lib/quality.py` and `views/method.py` so every golden-set, prompt-comparison, held-out, keyword-baseline, and AI-gate figure is computed dynamically from the result files.

**Files to Create / Modify:**
- `lib/quality.py` (golden agreement with denominators, holdout agreement with denominators, multi-class macro-F1 for AI vs `kw_repeat`, `prompt_comparison.json` loader/formatter, `evaluate_ai_gate()`)
- `views/method.py`
- `tests/test_quality.py` (assert computed golden/holdout agreements and macro-F1 match actual CSV values; static check confirming `views/method.py` has no hardcoded agreement/F1 literals)

**Tasks:**
1. **`lib/quality.py`:**
   - Compute golden-set (`n = 30`) agreement with denominators for `category`, `repeat_signal`, and `main_reason`.
   - Compute held-out (`n = 100`) agreement with denominators for `category`, `repeat_signal`, `main_reason`, and `kw_repeat`, plus macro-F1 for `repeat_signal` vs `kw_repeat` across all 4 `repeat_signal` classes.
   - Implement `evaluate_ai_gate(holdout_df)`: evaluates `repeat_signal_agreement >= 0.75` AND `ai_macro_f1 > kw_macro_f1` (returning status `ON`/`OFF` plus both raw accuracy and macro-F1 figures).
2. **`views/method.py`:**
   - Pipeline summary with runtime counts (`88,239` → `6,000` → `5,839` labelled → `5,349` relevant → `2,140` repeat signal).
   - Golden set table (agreement % + `x/30` denominators).
   - Prompt A vs B vs C & model comparison table from `prompt_comparison.json`.
   - Held-out test section (`n = 100` blind second-model audit before tuning): agreement % + `x/100` denominators, plus keyword baseline comparison (raw accuracy & macro-F1).
   - Documented list of 3 AI errors found and how Prompt C / rules corrected them (single-visit praise/complaint over-inference, redo/warranty vs repeat booking confusion, `main_reason` scope clarification).
   - Clear limits section (Play Store only, negativity bias, silent non-returners, 161 unlabelled rows, English/Hinglish skew, 500-char truncation, no user-level longitudinal tracking).
   - Prominent AI Gate status banner (`ON` / `OFF` with criteria).

**Tests & Verification:**
- Run `pytest`.
- Push to GitHub, confirm Streamlit Community Cloud redeploy, and share `pytest` output.

**Done-Check:**
- All golden and held-out numbers on `views/method.py` are computed from `data/` files (verified by `test_quality.py`).
- AI Gate status matches the spec §6 rule.

---

### Phase 5: Try It & Ask the Data (Live AI + Gate + Fallbacks)

**Objective:** Port the chosen labelling prompt/schema/normaliser from `urbanco_label_v2.py`, implement the rate-limited Gemini client (`lib/ai_client.py`) and saved fallbacks (`lib/fallback_examples.py`), and build `views/tryit.py` and `views/ask.py`.

**Files to Create / Modify:**
- `lib/labeller.py` (port `CAT`, `RS`, `WHY`, `OUTCOME`, `ISSUE`, `ALT`, `NEED`, `SCHEMA`, `DEF`, `PROMPT_C`, and `norm()` word for word from `urbanco_label_v2.py`; add `check_tryit_quality()` returning `"Borderline, needs a human check"` when `evidence` is not found in input text)
- `lib/fallback_examples.py` (real-row saved examples for Try-it and Ask-the-data, referencing real `Uxxxxx` IDs and `compute.py` STATS)
- `lib/compute.py` (add `build_ask_stats()` and `select_relevant_examples(..., limit=150)` ranked by keyword overlap)
- `lib/ai_client.py` (reads `st.secrets["GEMINI_API_KEY"]`; checks `evaluate_ai_gate()`; enforces 10/session cap + 300/UTC-day cap with `threading.Lock()`; model fallback chain; 15s timeout; malformed JSON handling without consuming cap; saved-example fallback on missing key / cap / gate OFF / error; never exposes raw errors)
- `views/tryit.py`
- `views/ask.py`
- `tests/test_ai_client.py` (mocked Gemini tests for caps, UTC rollover/lock, timeout, malformed JSON, fallback, Try-it borderline gate, Ask citation stripping)

**Tasks:**
1. **`lib/labeller.py` & `views/tryit.py`:**
   - Input box capped at `500` chars with privacy warning (`"Do not enter personal or account details. Pasted text is not stored."`).
   - Serialize pasted text strictly as JSON data; never treat as instructions; never persist input.
   - Apply `norm()` and `check_tryit_quality()` (`"Borderline, needs a human check"` when `evidence` phrase is missing or not found case-insensitively in the pasted text).
   - Display labels and safely highlighted `evidence` phrase. Never show `confidence`.
2. **`lib/compute.py` (`build_ask_stats`, `select_relevant_examples`) & `views/ask.py`:**
   - Compute `STATS` block purely in Python from `urbanco_labelled.csv`.
   - Select up to `150` rows ranked by keyword overlap, each tagged with `evidence_id` (`Uxxxxx`).
   - Include clickable suggested questions + free-text input.
   - Enforce prompt rules: answer only from `STATS` and examples, decline out-of-scope questions, give no advice.
   - Strip any cited ID not in the sent `<= 150` example IDs via `privacy.strip_invalid_citations()`.
3. **AI Gate & Fallback Integration:**
   - Both views check `evaluate_ai_gate()` and `ai_client` status; if Gate is OFF, key is missing, cap is hit, or API errors, render the saved-example fallback with a clear notice and zero raw errors.

**Tests & Verification:**
- Run `pytest` (including `test_ai_client.py`).
- Verify fallback mode locally with missing `GEMINI_API_KEY`, then verify live mode if key is configured.
- Push to GitHub, confirm Streamlit Community Cloud redeploy, and share `pytest` output.

**Done-Check:**
- Session cap stops live calls at 10; daily cap enforces 300/UTC day; malformed JSON does not consume quota.
- Try-it borderline gate triggers when `evidence` phrase is missing from text.
- Ask-the-data refuses out-of-scope questions, strips invalid `evidence_id` citations, and cites only real sent rows.

---

### Phase 6: Polish, 375 px Mobile Audit & Final Verification

**Objective:** Audit typography, colour-blind-safe visualisations, mobile responsiveness at `375px` width, and full acceptance coverage across all 8 screens.

**Files to Modify:**
- `app.py`, `.streamlit/config.toml`, and `views/*.py` (CSS/layout refinements for `>= 14px` text, chart horizontal overflow/wrapping at `375px`, consistent spacing and small-sample badges)
- `tests/*` (any regression tests for mobile/spec checks)

**Tasks:**
1. Verify minimum `14px` font size and colour-blind-safe Okabe–Ito / Wong palette across all Plotly charts and custom HTML/Markdown elements.
2. Inspect all 8 screens at `375px` viewport width (tables scroll cleanly, charts fit without clipping, filters stack cleanly, sidebar router works smoothly).
3. Re-verify every rule in `uc_engine_spec.md` §4 (no invented numbers, `n` shown everywhere, `n < 30` marked `"small sample"`, only `evidence_id` shown, no `confidence`, no raw errors, footer on every page, no prevalence claims).
4. Run full `pytest`, push final commit, confirm Streamlit Community Cloud redeploy, and present final `pytest` output and live URL verification.

**Done-Check:**
- Full `pytest` suite passes with zero failures/skips.
- All 8 screens usable at `375px` width on the live Streamlit Community Cloud deployment.

