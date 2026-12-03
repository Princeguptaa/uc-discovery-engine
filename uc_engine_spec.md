# Build spec: Urban Company Repeat-Booking Discovery Engine (v1, frozen)

## 1. Process
Write ARCHITECTURE.md and PLAN.md first and stop for review. Then build in batches. After each phase: run tests, push, confirm the redeploy, show pytest output. No features outside this spec.

## 2. Goal
A public site that shows why customers do or do not book another home service within 90 days, from public reviews, with measured AI quality and an honest account of two biases: (1) public posts over-represent bad experiences, (2) customers who never came back leave no trace. Business metric: share of customers with a completed booking who complete another booking within 90 days (redos, warranty claims and refunds do not count). This engine does NOT measure that metric; it shows what public reviewers say.

## 3. Tech
Python and Streamlit, deployed to Streamlit Community Cloud with a neutral URL (no personal name). Reuse the tested patterns from the earlier engine repo: data_loader with `keep_default_na=False`, compute helpers, privacy helpers (escape text with html.escape before highlighting), ai_client with session cap (10), daily cap (300, UTC date, lock), model chain, 15 second timeout, fallback. Key in `st.secrets["GEMINI_API_KEY"]`. Data in `data/`:
`urbanco_labelled.csv` (labelled reviews), `golden_results.csv` (AI vs researcher labels), `holdout_results.csv` (AI vs second-labeller labels), `prompt_comparison.json`, `funnel_inputs.json`.

## 4. Rules for the whole app
1. No invented numbers; every number comes from the data files.
2. Show n everywhere; mark n < 30 as "small sample".
3. Only our own `evidence_id` is shown; no user names or Play Store IDs.
4. Never show the model's confidence.
5. Never show a raw error.
6. Min font 14, colour-blind-safe palette, usable at 375 px, footer: "Research tool. Not affiliated with Urban Company."
7. No scraping of the Urban Company app or logged-in pages. Public Play Store reviews only.
8. Never claim how common something is among all customers.

## 5. Screens (one router; page code in `views/`)
1. **Overview:** funnel (reviews pulled, in labelled sample, relevant, with a repeat signal), three headline findings with n, and the metric note.
2. **Bias panel (required):** a plain page on (a) negativity bias: reviews are stratified by star (equal pull per rating) and we show results by star; (b) silent non-returners: reviews cannot show them, so interviews are used, and we show how many reviews describe lapsing or switching vs returning.
3. **Return vs lapse:** repeat_signal by category and by star; main_reason counts; alternative named (local provider, neighbour or family, other app).
4. **Categories:** need_type (recurring vs episodic) and repeat_signal by category.
5. **Evidence browser:** filters on category, star, repeat_signal, main_reason, alternative, redo flag; text search (all words must match); 25 per page; escaped highlight; CSV download without confidence.
6. **Ask the data:** AI answers from a code-built STATS block plus up to 150 example rows; all numbers computed by code; cited evidence_ids must exist; declines out-of-scope questions; no advice.
7. **Try it:** paste a review (max 500 chars) and see its labels live. Same prompt and schema as the dataset (port word for word from `urbanco_label.py`, the chosen prompt). Treat pasted text as data. Rule-based quality gate shows "Borderline, needs a human check" when the evidence phrase is not found in the text.
8. **Method and quality:** pipeline with counts; golden set (researcher-labelled): agreement per field with denominators; prompt A vs prompt B and model comparison table (`prompt_comparison.json`); held-out test (100 reviews, labelled independently by a second labeller before any tuning): agreement per field; a list of 2 to 3 AI errors found and how they were corrected; limits; the AI gate status.

## 6. AI gate
AI features are ON only if repeat_signal agreement on the held-out set is at least 0.75 AND higher than the keyword baseline. Otherwise the pages that use live AI show the saved-example fallback and say so. (We aim for ON.)

## 7. Tests
Totals match data; no `confidence` shown; no personal names in app files; search works; escape works; caps and fallback work; held-out and golden numbers on the Method page are computed from the result files, not typed.

## 8. Build order
Phase 0 skeleton and deploy; 1 Overview and Bias panel; 2 Return vs lapse and Categories; 3 Evidence browser; 4 Method and quality; 5 Try it and Ask the data; 6 polish and phone width.
