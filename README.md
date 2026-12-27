# Zippto Night Owl — Late-Night Delivery Profitability Analysis

**Is midnight–4 AM dark-store delivery making or losing money — and should Zippto continue it?**

A complete, reproducible, submission-ready Data Analyst project built with **Python, Pandas, DuckDB SQL, SciPy, Matplotlib, Plotly, Streamlit, and Pytest**.

---

## Key Headline Findings

- **Night Owl currently loses `₹21.52/order`** (`−₹6,31,513` across 29,343 night orders in Weeks 9–16), while **Day earns `+₹97.17/order`** (`+₹1.40 Cr`).
- **Strong product-market fit:** `16.89%` order share and **`85.72%` night repeat rate** (7,687 / 8,968 night customers ordered 2+ times).
- **Free delivery buys volume, not profit:** A randomized experiment (n = 42,000 assigned users) showed **`+14.85%` lift** in night orders/user (`p = 1.66e-10`), **but destroyed `₹12,477` per 1,000 assigned users** in unit margin before fixed store cost.
- **City density drives losses:** Hyderabad (`−₹52.14/order`) and Gurugram (`−₹50.65/order`) drive **83.8%** of total losses; **scaling actual Control-arm behaviour (`₹25` fee) turns Bengaluru profitable (`+₹7.90/order`)** and brings Mumbai near breakeven (`−₹0.74/order`).
- **Recommendation:** **Continue selectively** — end free delivery immediately, keep Bengaluru & Mumbai, and consolidate (4→2 hubs) or pause Gurugram & Hyderabad.

---

## Project Structure

```text
Zippto-Night-Owl-Analysis/
├── .streamlit/config.toml              # Dark-mode executive BI theme
├── data/
│   ├── raw/                            # Original untouched source files (read-only)
│   └── processed/                      # Cleaned Parquet/CSV datasets, cleaning_log.json, DuckDB DB
├── src/
│   ├── config.py                       # Centralized relative paths & business definitions
│   ├── inspect_raw.py                  # Phase 1: Forensic audit of all raw files
│   ├── clean_data.py                   # Phase 3: Reproducible cleaning & feature pipeline
│   ├── build_db.py                     # Phase 4a: Build DuckDB analytical database
│   ├── run_sql.py                      # Phase 4b: Execute all SQL & reconcile Q1–Q12 vs Python
│   └── analyze_experiment_and_econ.py  # Phase 5: Unit economics, A/B stats, bonus & PNG charts
├── sql/
│   ├── 01_data_quality_checks.sql      # Raw & clean QA validation queries
│   ├── 02_answer_all_12_questions.sql  # Executable SQL for Q1–Q12
│   ├── 03_unit_economics.sql           # P&L, hourly, store-level & breakeven queries
│   ├── 04_city_and_hourly_analysis.sql # City × period, 16-week trends, promos, SLA
│   └── 05_customer_and_experiment.sql  # Repeat buckets, balance checks, ITT, observational
├── dashboard/
│   ├── app.py                          # Page 1: Executive Overview
│   ├── data_loader.py                  # Shared loaders, INR formatters, Plotly theme, filters
│   └── pages/
│       ├── 2_Night_vs_Day.py           # Page 2: Demand, SLA paradox & unit economics
│       ├── 3_City_Performance.py       # Page 3: City GMV, night CM, refunds & ₹25 projection
│       ├── 4_Customer_Behaviour.py     # Page 4: Repeat rate, buckets & observational bonus
│       ├── 5_Experiment_Analysis.py    # Page 5: Free-delivery A/B test & balance checks
│       └── 6_Forecast_and_Ask_Data.py  # Page 6: Bonus 4-week forecast & grounded Ask-the-Data
├── outputs/                            # JSON/MD/CSV analytical exports & charts/*.png
├── reports/
│   ├── cfo_memo.md                     # One-page executive CFO decision memo
│   ├── final_report.md                 # Complete analytical report
│   ├── data_dictionary.md              # Full schema & engineered column documentation
│   ├── data_quality_report.md          # Data-quality findings & step-by-step row audit
│   └── judging_criteria_checklist.md   # Requirement traceability checklist
├── tests/
│   └── test_pipeline.py                # Automated Pytest validation suite
├── requirements.txt
└── .gitignore
```

---

## How to Run (Windows PowerShell)

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the complete pipeline end-to-end
python src\inspect_raw.py
python src\clean_data.py
python src\build_db.py
python src\run_sql.py
python src\analyze_experiment_and_econ.py

# 4. Run automated tests
pytest -v

# 5. Launch the interactive Streamlit dashboard
streamlit run dashboard\app.py
```

---

## Methodology Highlights

- **Timezone safety:** `102,224` `legacy_pos` rows ending in `'Z'` are converted UTC → IST (`+05:30`); `238,025` `app` rows (already IST) are untouched.
- **Cross-system deduplication:** All `3,702` duplicate `order_id` rows (`1,133` exact string + `2,569` cross-system/format/spelling) are verified field-identical before removal.
- **Refund linkage:** All `10,005` unique `-R` refund rows carry a **+6.0-hour timestamp lag**, so each is linked to its parent `order_id` to prevent misclassifying **4,303** refunds across Night/Day and **33** across launch.
- **SQL reconciliation:** All **34** DuckDB SQL queries execute cleanly; **25/25** Q1–Q12 reconciliation assertions match independent Pandas code exactly.
- **Experiment rigor:** Customer-level Intention-to-Treat analysis across all `42,000` assigned users (including zero-order users), with SRM check (`p = 0.339`), covariate balance checks, Welch *t*-test, Mann-Whitney U, and 5,000-iteration bootstrap 95% CIs.
- **Store-night allocation:** Complete `16 stores × 56 nights = 896` store-night spine ensures zero-order store-nights are never silently dropped.

---

## Key Deliverables

- **CFO Memo:** [`reports/cfo_memo.md`](reports/cfo_memo.md)
- **Final Report:** [`reports/final_report.md`](reports/final_report.md)
- **SQL Results Export:** [`outputs/sql_results.md`](outputs/sql_results.md)
- **Data Dictionary:** [`reports/data_dictionary.md`](reports/data_dictionary.md)
- **Data Quality Report:** [`reports/data_quality_report.md`](reports/data_quality_report.md)

---

##Live dashboard : https://jananishree-g-zippto-night-owl-dashboardapp-7h7jo5.streamlit.app/?utm_source=chatgpt.com
