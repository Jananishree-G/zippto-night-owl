# Independent Analytical & Technical Audit — Zippto Night Owl

**Audit Date:** 27 December 2026  
**Scope:** Full post-redesign audit of raw data integrity, all 12 mandatory answers, DuckDB SQL vs Python reconciliation, unit economics, store-night allocation, refund matching, free-delivery experiment statistics, dashboard consistency, and code quality.  
**Method:** Independent recomputation directly from `data/raw/` (bypassing `data/processed/` and `outputs/`), fresh DuckDB SQL execution, AST static import scan, Pytest execution, Streamlit `AppTest` checks, and live HTTP server startup probe.

---

## Audit Summary Table

| # | Audit Area | Verification Performed | Result | Evidence | Remaining Issues |
|---|---|---|---|---|---|
| 1 | **Raw Data Integrity** | Verified exact file set and byte sizes in `data/raw/` match initial project state (`orders.csv`: 36,922,116 bytes; all 9 files present, zero modifications). | **PASS** | File size audit matched 9/9 files exactly. | None |
| 2 | **All 12 Assignment Answers (Q1–Q12)** | Recomputed all 12 metrics from scratch directly from `data/raw/` CSVs/JSON and asserted exact equality against `outputs/reconciliation.json`. | **PASS** | **25/25 exact matches** (zero rounding or logic drift). | None |
| 3 | **SQL vs. Python Reconciliation** | Re-executed `src/run_sql.py` (34 queries across 5 SQL files in DuckDB) after light refactoring of `src/run_sql.py`. | **PASS** | **25/25 checks passed**; `02_answer_all_12_questions.sql` matches Pandas exactly. | None |
| 4 | **Contribution Margin Calculations** | Recomputed `0.22 * (gmv - discount) + delivery_fee - rider_cost - packaging - night_store_cost` directly from raw files and `cost_sheet.json`. | **PASS** | Night: **−₹21.52/ord** (`−₹631,513.43` total); Day: **+₹97.17/ord** (`+₹14,030,313.76` total); Hyderabad **−₹52.14/ord**, Gurugram **−₹50.65/ord**, Mumbai **−₹9.41/ord**, Bengaluru **−₹1.77/ord**. | None |
| 5 | **Zero-Order Store-Night Allocation** | Verified 16 night-enabled stores × 56 post-launch dates = **896 store-nights** × ₹2,300 = **₹2,060,800.00**, plus synthetic unit test with a 0-order store-night in `tests/test_pipeline.py`. | **PASS** | Total cost conservation exact (`₹2,060,800.00`); `test_zero_order_store_night_included_in_cost_spine` passed. | None |
| 6 | **Refund Matching (+6h Lag)** | Recomputed `-R` → parent `order_id` join from raw data; checked lag distribution and night/day misclassification risk. | **PASS** | `10,005` unique refunds, `0` unmatched, median lag = `6.00 h`, **`4,303`** would misclassify Night/Day if using refund row's own timestamp. Night refund rate = `2.72%`, Day = `1.81%`. | None |
| 7 | **Experiment Denominator & Lift** | Rebuilt user-level table across all `42,000` assigned users (including zero-order users) from `experiment_assignment.csv` and raw orders. | **PASS** | Free Delivery: `0.7467` (`15,754 / 21,098`); Control: `0.6501` (`13,589 / 20,902`); Lift = **`+14.85%`**. | None |
| 8 | **Confidence Intervals & Significance** | Re-ran Welch *t*-test and independent 5,000-iteration bootstrap CI with a **different RNG seed (99 vs production 42)**. | **PASS** | Welch `t = 6.3914`, `p = 1.66e-10` (exact match). Bootstrap 95% CI: `[10.05%, 19.81%]` vs saved `[10.03%, 19.82%]`. | Minor 2.95-day account tenure diff (`p = 0.0088`) documented transparently; SRM/city/pre-orders/pre-GMV all pass. |
| 9 | **Dashboard Metric Consistency & Zero Hardcoding** | Removed hardcoded City Performance KPI (`32123771.74`), hardcoded Control-arm projection table, and hardcoded callout numbers; replaced with live calculations from Parquet/JSON. Verified `compute_control_arm_projection()` output against earlier independent check. | **PASS** | Bengaluru `+₹75,430 (+₹7.90/ord)`, Mumbai `−₹6,086 (−₹0.74/ord)`, Hyderabad `−₹210,871 (−₹43.85/ord)`, Gurugram `−₹226,502 (−₹47.92/ord)`. | None |
| 10 | **Business Recommendation Validity** | Checked recommendation ("Continue Selectively": end free delivery, keep Bengaluru & Mumbai, consolidate/pause Gurugram & Hyderabad) against unit CM, repeat rate, and Control-arm projection. | **PASS** | Directly supported by randomized profitability loss (`−₹12,477 / 1k users` before store cost) and strong `85.72%` repeat rate. | Hub consolidation in Gurugram/Hyderabad requires real-world delivery-radius SLA validation before rollout. |
| 11 | **Automated Tests, Code Quality & Server Probe** | Ran AST unused-import scan, `pytest -v`, Streamlit `AppTest` across all 6 pages + filter/empty-state/Ask-Data paths, and live HTTP probe against `/_stcore/health`. | **PASS** | **0** unused imports; **13/13 Pytest passed** (2.28s); **6/6 pages passed `AppTest`**; `/_stcore/health == ok`. | None |

---

## Independent Verification Snapshot (Q1–Q12 Exact Values)

| Q# | Metric | From-Scratch Audit | Saved SQL/Python Output | Match |
|---:|---|---:|---:|---|
| Q01 | Delivered orders (16 weeks) | `316,981` | `316,981` | Exact |
| Q02 | Net GMV — Bengaluru / Mumbai / Gurugram / Hyderabad | `₹32,123,771.74` / `₹29,164,027.49` / `₹17,017,372.66` / `₹16,815,852.52` | Identical | Exact |
| Q03 | Night order share (%) | `16.89%` | `16.89%` | Exact |
| Q04 | AOV — Night / Day | `₹475.08` / `₹575.30` | `₹475.08` / `₹575.30` | Exact |
| Q05 | On-time % — Night / Day | `80.31%` / `66.58%` | `80.31%` / `66.58%` | Exact |
| Q06 | CM / order — Night / Day | `−₹21.52` / `+₹97.17` | `−₹21.52` / `+₹97.17` | Exact |
| Q07 | Worst city night CM / order | `Hyderabad (−₹52.14)` | `Hyderabad (−₹52.14)` | Exact |
| Q08 | Night repeat rate (%) | `85.72%` | `85.72%` | Exact |
| Q09 | Refund rate (% GMV) — Night / Day | `2.72%` / `1.81%` | `2.72%` / `1.81%` | Exact |
| Q10 | Duplicate order rows removed | `3,702` | `3,702` | Exact |
| Q11 | Raw UTC rows | `102,224` | `102,224` | Exact |
| Q12 | Experiment: Free Deliv / Control / Lift | `0.7467` / `0.6501` / `+14.85%` | `0.7467` / `0.6501` / `+14.85%` | Exact |

---

## Remaining Open Items (Non-Blocking)

1. **Git not initialized:** Project directory is not a Git repository, so a full pre-redesign backup of `dashboard/`, `.streamlit/`, and `src/` was saved outside the repository root prior to edits.
2. **External rubric document absent:** Official `M1–M7` criterion definitions were not included in `data/raw/` (documented in `reports/judging_criteria_checklist.md`).
3. **Minor covariate imbalance:** Account tenure differs by 2.95 days (`p = 0.0088`) between experiment arms; negligible in business magnitude and transparently flagged on Page 5 and in the Final Report.
