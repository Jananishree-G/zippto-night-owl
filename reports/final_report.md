# Zippto Night Owl — Final Analytical Report

**Project Title:** Zippto Night Owl — Are Late-Night Orders Making or Losing Money?  
**Dataset:** Zippto Night Owl v1.1 (16 weeks: 3 August 2026 – 22 November 2026 IST; Night launch: Week 9, 28 September 2026)  
**Engine:** Python (Pandas, NumPy, SciPy, Matplotlib) + DuckDB SQL + Streamlit / Plotly + Pytest  

---

## 1. Executive Summary

Zippto launched midnight–4:00 AM (`00:00–03:59 IST`) dark-store delivery on **28 September 2026** across **16 night-enabled stores** (4 each in Bengaluru, Mumbai, Gurugram, and Hyderabad), paired with a randomized **free-delivery experiment** (`₹0` vs `₹25` night delivery fee) covering all **42,000 customers**.

**Key Headline Findings:**
- **Overall Profitability:** Night Owl **lost ₹6,31,513.43** over its first 8 weeks (**−₹21.52 per order**; **−₹24.36/order** after refund goods margin), while Day delivery earned **+₹1,40,30,313.76** (**+₹97.17 per order**). Only **141 of 896 store-nights (15.74%)** broke even.
- **Root Cause #1 — Subsidy Design:** Free delivery lifted night orders per assigned user by **+14.85%** (0.7467 vs 0.6501, *p* = 1.66 × 10⁻¹⁰), but **destroyed ₹12,477 per 1,000 assigned users** in causal unit margin before fixed store cost. It did **not** significantly increase first-time night trial (*p* = 0.377).
- **Root Cause #2 — City Store Density:** Hyderabad (**−₹52.14/order**) and Gurugram (**−₹50.65/order**) account for **83.8%** of total night losses due to low store-night volume (22.6 and 23.4 orders/store-night vs 45.0 in Bengaluru).
- **Product-Market Fit Is Strong:** **85.72%** of night customers placed **2+ night orders** within 8 weeks, and night share reached **16.89%** of all post-launch orders.
- **Recommendation:** **Continue Selectively.** End free delivery immediately (revert to ₹25 fee), keep Bengaluru (projected **+₹7.90/order** profitable) and Mumbai (projected **−₹0.74/order** near-breakeven), and consolidate Gurugram & Hyderabad from 4 → 2 hubs or pause them.

---

## 2. Business Problem & Objectives

1. Clean 340,249 raw order rows across mixed source systems, timezones, city spellings, duplicates, test orders, and lagged refunds into a single auditable source of truth.
2. Answer all **12 mandatory business questions** accurately with executable SQL reconciled against independent Python calculations.
3. Evaluate unit economics and contribution margin for Night vs Day, by city, hour, and store — properly allocating fixed night store costs (`₹2,300/store-night`) across all night-enabled store-nights.
4. Evaluate the randomized free-delivery experiment at the **customer level** (all assigned users in the denominator), testing both order lift and profitability impact.
5. Deliver an executive CFO memo, an interactive multi-page Streamlit BI dashboard, and automated Pytest validation.

---

## 3. Dataset Description & Data Dictionary

Full schema documentation, primary/foreign keys, and engineered columns are detailed in [data_dictionary.md](data_dictionary.md). Summary:
- `orders.csv`: `340,249` raw rows (15 cols), Weeks 1–16 (`3 Aug – 22 Nov 2026`).
- `customers.csv`: `42,000` unique customers (4 cities).
- `stores.csv`: `28` stores (16 `night_enabled = True`, 4 per city; 12 day-only).
- `riders.csv`: `240` riders (60 per city).
- `experiment_assignment.csv`: `42,000` customers (`21,098` `free_delivery`, `20,902` `control`, all assigned `2026-09-28`).
- `cost_rider_by_hour.csv`: hourly rider payout (`₹58` for 00–03, `₹42` for 04–05 & 22–23, `₹34` for 06–21).
- `cost_sheet.json`: `22%` goods margin, `₹7` packaging/order, `₹2,300` night store cost per night-enabled store per night.

---

## 4. Data Quality Issues & Cleaning Methodology

Full audit trail: [data_quality_report.md](data_quality_report.md) and `data/processed/cleaning_log.json`.

| Cleaning Step | Rows In | Rows Out | Key Action / Finding |
|---|---:|---:|---|
| Raw `orders.csv` | — | `340,249` | Untouched in `data/raw/` |
| 1. Standardize city & dtypes | `340,249` | `340,249` | 13 raw city spellings → 4 canonical cities (`102,359` rows normalized) |
| 2. Convert UTC → IST (+05:30) | `340,249` | `340,249` | `102,224` `legacy_pos` (`Z`) rows converted; `238,025` `app` rows untouched |
| 3. Deduplicate by `order_id` | `340,249` | `336,547` | **`−3,702`** duplicates removed (`1,133` exact + `2,569` cross-system/format; 0 field conflicts verified) |
| 4. Exclude test orders | `336,547` | `335,647` | **`−900`** unique test orders removed (`917` raw − `17` duplicate test rows) |
| 5. Link refunds to parent | `335,647` | `335,647` | `10,005` unique `-R` refunds preserved & joined to parent `order_id` (`+6.0h` lag verified!) |
| 6. Filter `orders_delivered` | `335,647` | **`316,981`** | Delivered orders enriched with linked refund amounts, dimensions, rider cost, & store-night cost |

**Critical Forensic Catch — Refund Timestamp Lag:** Every `REFUNDED` row is stamped **exactly 6.0 hours** after its parent delivery. Assigning refunds using their own timestamp instead of linking by `order_id` would misclassify **4,303** refunds across Night vs Day and **33** refunds across the launch boundary (`2026-09-28`).

---

## 5. Definitions & Core Assumptions

- **Night:** Delivered orders placed from `00:00:00` to `03:59:59 IST` (hours 0, 1, 2, 3). **Day:** All other hours (`04:00–23:59 IST`; in practice delivered orders occur in hours 06–23).
- **Since launch:** Orders placed on or after `2026-09-28 00:00:00 IST` (Weeks 9–16, 56 days).
- **Net GMV:** `SUM(gmv) − SUM(refunded GMV)` using linked parent-order classification.
- **Net Revenue:** `0.22 × (gmv − discount) + delivery_fee` (exact `cost_sheet.json` formula).
- **Night Store Cost Allocation:** `16 night-enabled stores × 56 nights = 896 store-nights × ₹2,300 = ₹20,60,800.00` (complete `store_id × calendar date` spine built to guarantee zero-order store-nights are never dropped; empirically 0 zero-order store-nights occurred, min 10 orders/store-night).
- **Contribution Margin (Primary, Q6/Q7):** `Net Revenue − Rider Cost − Packaging Cost − Allocated Night Store Cost`. A sensitivity deducting `22% × refunded GMV` is also reported separately.

---

## 6. Answers to All 12 Mandatory Business Questions

All 12 answers were executed in **DuckDB SQL** (`sql/02_answer_all_12_questions.sql`) and reconciled **25/25** against independent Python Pandas calculations (`outputs/reconciliation.json`).

| Q# | Business Question | Final Numerical Answer | Interpretation & Key Notes | SQL Block |
|---:|---|---|---|---|
| **1** | Delivered orders after cleaning (all 16 weeks) | **`316,981`** | Excludes 3,702 duplicates, 900 unique test orders, 10,005 refund rows, and 8,661 cancelled orders. | `Q01` |
| **2** | Net GMV by city since launch (ranked) | **1. Bengaluru:** `₹32,123,771.74` (`₹3.21 Cr`)<br>**2. Mumbai:** `₹29,164,027.49` (`₹2.92 Cr`)<br>**3. Gurugram:** `₹17,017,372.66` (`₹1.70 Cr`)<br>**4. Hyderabad:** `₹16,815,852.52` (`₹1.68 Cr`) | Bengaluru & Mumbai generate **64.4%** of total post-launch Net GMV (`₹95.12M` / `₹9.51 Cr` total). | `Q02` |
| **3** | Share of orders since launch that are night (%) | **`16.89%`** | `29,343` night orders out of `173,726` total delivered orders since launch (`144,383` day). | `Q03` |
| **4** | Average order value (GMV), night vs day since launch | **Night:** `₹475.08` (median `₹429.37`)<br>**Day:** `₹575.30` (median `₹519.79`) | Night baskets are **₹100.22 smaller (−17.4%)**, compressing goods gross margin by ₹22/order. | `Q04` |
| **5** | On-time % (delivered ≤ promised min), night vs day | **Night:** `80.31%` (`23,566 / 29,343`)<br>**Day:** `66.58%` (`96,136 / 144,383`) | **SLA paradox:** Night takes longer (`12.51 min` vs `9.12 min`), but has a wider **15-min** promise vs Day's **10-min**. | `Q05` |
| **6** | Contribution margin per order, night vs day | **Night:** **`−₹21.52`** (`−₹6,31,513.43` total)<br>**Day:** **`+₹97.17`** (`+₹1,40,30,313.76` total) | Night faces ₹58 rider cost, ₹70.23 store cost/order, and smaller baskets + ₹0 free-delivery subsidy. (After refund goods margin: Night `−₹24.36/ord`.) | `Q06` |
| **7** | City with most negative CM per night order | **`Hyderabad` (`−₹52.14 / order`)** | Hyderabad (`−₹52.14`, `−₹2.64L`) edges out Gurugram (`−₹50.65`, `−₹2.65L`); Mumbai `−₹9.41`; Bengaluru `−₹1.77`. | `Q07` |
| **8** | Night repeat rate (% of night users with ≥2 orders) | **`85.72%`** | `7,687` of `8,968` unique night customers placed 2+ night orders since launch. Very strong retention! | `Q08` |
| **9** | Refund rate (refunded GMV % of GMV), night vs day | **Night:** **`2.72%`** (`₹3,78,998 / ₹1.39 Cr`)<br>**Day:** **`1.81%`** (`₹15,03,783 / ₹8.31 Cr`) | Order-count refund rate: Night `4.62%`, Day `2.99%`. Night refunds are **1.5×** higher than Day. | `Q09` |
| **10** | Duplicate order rows removed | **`3,702`** | `1,133` exact raw duplicates + `2,569` cross-system/format duplicates (non-test only: `3,685`; test dups: `17`). | `Q10` |
| **11** | Raw rows with timestamps stamped in UTC | **`102,224`** (`30.04%`) | 100% 1:1 agreement between trailing `'Z'` suffix and `source_system = 'legacy_pos'`. | `Q11` |
| **12** | Experiment: night orders/assigned user & % lift | **Free Delivery:** `0.7467` (`15,754 / 21,098`)<br>**Control:** `0.6501` (`13,589 / 20,902`)<br>**Lift:** **`+14.85%`** | 95% bootstrap CI `[+10.03%, +19.82%]`, Welch *p* = `1.66 × 10⁻¹⁰`, Mann-Whitney *p* = `0.016`. | `Q12` |

> Full executable SQL queries are in [`sql/02_answer_all_12_questions.sql`](../sql/02_answer_all_12_questions.sql) and full query result tables are exported in [`outputs/sql_results.md`](../outputs/sql_results.md).

---

## 7. Unit Economics & Profitability Deep Dive

![Unit Economics Breakdown](../outputs/charts/02_unit_economics_night_vs_day.png)

| P&L Line Item (Since Launch, W9–16) | Night (Total ₹) | Night (₹/Order) | Day (Total ₹) | Day (₹/Order) |
|---|---:|---:|---:|---:|
| Delivered Orders | `29,343` | — | `144,383` | — |
| Gross GMV | `₹1,39,40,154` | `₹475.08` | `₹8,30,63,651` | `₹575.30` |
| Discounts | `₹3,18,079` | `₹10.84` | `₹16,93,107` | `₹11.73` |
| Goods Margin (22% of GMV − disc) | `₹29,96,857` | `₹102.13` | `₹1,79,01,520` | `₹123.99` |
| Delivery Fee Collected | `₹3,39,725` | `₹11.58` | `₹21,65,745` | `₹15.00` |
| **Net Revenue** | **`₹33,36,582`** | **`₹113.71`** | **`₹2,00,67,265`** | **`₹138.99`** |
| Rider Payout | `−₹17,01,894` | `−₹58.00` | `−₹50,26,270` | `−₹34.81` |
| Packaging Cost | `−₹2,05,401` | `−₹7.00` | `−₹10,10,681` | `−₹7.00` |
| **CM Before Fixed Store Cost** | **`₹14,29,287`** | **`₹48.71`** | **`₹1,40,30,314`** | **`₹97.17`** |
| Fixed Night Store Cost (896 × ₹2,300) | `−₹20,60,800` | `−₹70.23` | `₹0` | `₹0.00` |
| **Contribution Margin (Primary)** | **`−₹6,31,513`** | **`−₹21.52`** | **`₹1,40,30,314`** | **`₹97.17`** |
| Less: 22% × Refunded GMV (Sensitivity) | `−₹83,380` | `−₹2.84` | `−₹3,30,832` | `−₹2.29` |
| **CM After Refund Margin** | **`−₹7,14,893`** | **`−₹24.36`** | **`₹1,36,99,482`** | **`₹94.88`** |

![Hourly Orders and CM](../outputs/charts/01_hourly_orders_and_cm.png)

- **Hourly profile:** Night orders taper sharply from hour `00` (`12,281`) → `01` (`8,796`) → `02` (`5,303`) → `03` (`2,963`). Per-order CM stays roughly flat (`−₹21.24` to `−₹21.84`) because the fixed store cost is averaged over each store-night's total orders.
- **Weekly trend:** Pre-launch Weeks 1–8 average ~17,900 day orders/week; post-launch Week 9 jumps to ~21,700 total orders/week with the addition of Night Owl.

![Weekly Orders Trend](../outputs/charts/04_weekly_orders_trend.png)

---

## 8. City-Wise Performance & Strategic Simulation

![City Night Profitability](../outputs/charts/03_city_night_profitability.png)

| City | Night Orders | Orders / Store-Night | Profitable Store-Nights | CM Before Store / Ord | Store Cost / Ord | Total CM (Mixed Fee) | Proj. CM @ ₹25 Fee |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Bengaluru** | `10,070` | `45.0` | `98 / 224 (43.8%)` | `₹49.39` | `₹51.16` | `−₹17,816 (−₹1.77)` | **`+₹75,430 (+₹7.90)`** |
| **Mumbai** | `8,973` | `40.1` | `42 / 224 (18.8%)` | `₹48.01` | `₹57.42` | `−₹84,422 (−₹9.41)` | `−₹6,086 (−₹0.74)` |
| **Gurugram** | `5,239` | `23.4` | `0 / 224 (0.0%)` | `₹47.68` | `₹98.34` | `−₹265,380 (−₹50.65)` | `−₹226,502 (−₹47.92)` |
| **Hyderabad** | `5,061` | `22.6` | `1 / 224 (0.4%)` | `₹49.65` | `₹101.80` | `−₹263,896 (−₹52.14)` | `−₹210,871 (−₹43.85)` |

*Projections scale each city's actual Control-arm order rate and unit margin (`₹61.99/order` avg before fixed cost, breakeven = **37.1 orders/store-night**) to 100% of assigned users.*

---

## 9. Free-Delivery Experiment Analysis

![Experiment Lift vs Profit](../outputs/charts/05_experiment_lift_vs_profit.png)

### Randomization & Balance Checks (All 42,000 Assigned Users)
- **Sample Ratio Mismatch (50/50 χ²):** `21,098` vs `20,902`, `χ² = 0.9147`, ***p* = `0.3389`** → **PASS**
- **City mix (χ²):** ***p* = `0.4925`** → **PASS**
- **Pre-launch orders/user:** `3.4076` vs `3.4141`, ***p* = `0.8257`** → **PASS**
- **Pre-launch GMV/user:** `₹1,961.78` vs `₹1,972.91`, ***p* = `0.5337`** → **PASS**
- **Account tenure at launch:** `253.62` vs `256.57` days, ***p* = `0.0088`** → Minor 2.95-day (1.1%) imbalance detectable only due to large sample size; negligible economically.

### Primary & Supporting User-Level Results (ITT)
- **Primary metric (night orders / assigned user):** `0.7467` vs `0.6501` (**`+0.0966`**, **`+14.85%` lift**; Welch 95% CI `[+0.0670, +0.1262]`, Bootstrap 95% CI `[+10.03%, +19.82%]`, Welch *t* = `6.39`, *p* = `1.66 × 10⁻¹⁰`, Mann-Whitney *p* = `0.0160`).
- **Trial conversion (`≥1` night order):** `21.53%` vs `21.18%` (`+1.67%`, ***p* = `0.377` — NOT significant**).
- **Repeat night user rate (`≥2` orders among all assigned):** `18.97%` vs `17.63%` (`+7.59%`, *p* = `0.00039`).
- **Incremental GMV / 1,000 users:** `+₹46,571`.
- **Incremental CM before store cost / 1,000 users:** **`−₹12,477`** (`₹27.82` vs `₹40.30` per user, *p* = `5.5 × 10⁻⁴⁸`).
  *(Note: Using CM **before** fixed store cost gives the true causal incremental profit impact because fixed store costs do not scale with orders.)*
- **Spillover to daytime orders:** `3.4539` vs `3.4213` (`+0.95%`, ***p* = `0.275` — no significant spillover or cannibalization**).
- **Verdict:** **Stop free delivery.** It is statistically convincing on volume, but economically value-destructive.

---

## 10. Bonus Analyses (Separate from Mandatory Q1–Q12)

1. **Observational Daytime Behaviour:** Night orderers (`8,968`) and Day-only users (`33,032`) show virtually identical daytime ordering pre-launch (`3.45` vs `3.40`) and post-launch (`3.44` vs `3.44`). *Strictly observational — not causal.*
2. **4-Week Night Demand Forecast (Weeks 17–20):** Day-of-Week seasonal mean baseline trained on 56 post-launch days forecasts **`14,672` night orders** over Weeks 17–20 (`~3,668/week`, 95% PI `[3,507, 3,829]`). Holdout backtest (Weeks 15–16): **MAE = `23.4` orders/day**, **RMSE = `29.3`**, **MAPE = `4.76%`**. *Caveat:* Linear trend slope is **`−1.039` orders/day (*p* < `0.0001`)**, signaling mild post-launch decay.

![4-Week Night Forecast](../outputs/charts/06_forecast_4w_night.png)

---

## 11. Interactive Dashboard

An interactive 6-page Streamlit + Plotly dashboard is implemented in `dashboard/app.py` and `dashboard/pages/`:
1. **Executive Overview** (`app.py`)
2. **Night vs. Day Analysis** (`2_Night_vs_Day.py`)
3. **City Performance** (`3_City_Performance.py`)
4. **Customer Behaviour** (`4_Customer_Behaviour.py`)
5. **Experiment Analysis** (`5_Experiment_Analysis.py`)
6. **Bonus: 4-Week Forecast & Grounded Ask-the-Data** (`6_Forecast_and_Ask_Data.py`)

Run from project root: `streamlit run dashboard/app.py`.

---

## 12. Limitations & Conclusion

- **Cost model scope:** Uses `cost_sheet.json` parameters only; excludes dark-store CapEx, customer support/refund processing labor, and marketing acquisition spend.
- **Short post-launch window:** 8 weeks (56 days) cannot capture annual seasonality or holiday surges.
- **Store consolidation assumption:** Reducing Gurugram/Hyderabad from 4 → 2 night hubs assumes delivery radius and SLA remain viable under 2-store coverage.
- **Minor covariate imbalance:** Account tenure differs by 2.95 days (*p* = 0.0088) between experiment arms (unlikely to drive a 14.85% lift, but documented for transparency).

**Conclusion:** Zippto Night Owl has proven customer demand (`16.89%` share, `85.72%` repeat rate) and healthy unit margin at full delivery fee (`+₹61.99/order` before store cost). The loss is a **pricing and network-density problem, not a demand problem**. Ending free delivery and right-sizing Gurugram/Hyderabad converts Night Owl from a ₹6.32L drag into a disciplined, scalable growth channel.
