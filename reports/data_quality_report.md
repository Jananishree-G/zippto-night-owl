# Data Quality Report — Zippto Night Owl

**Source:** `data/raw/` (read-only; never modified)  
**Pipeline:** `src/clean_data.py` → `data/processed/`  
**Audit Log:** `data/processed/cleaning_log.json`

## 1. Executive Summary of Data Quality Issues

A forensic audit of all 340,249 raw order rows and 5 dimension/cost files uncovered **6 distinct data-quality issues**, all cleanly resolved with zero unresolved anomalies:

| # | Issue | Scope (Raw Rows) | Severity | Resolution |
|---|---|---|---|---|
| 1 | **Mixed UTC and IST timestamps** | `102,224` UTC rows (`30.04%`) | **Critical** | `legacy_pos` rows end in `Z` (100% 1:1 alignment with `source_system == 'legacy_pos'`). Converted UTC → IST (+05:30). `app` rows (238,025) left unchanged. |
| 2 | **Duplicate order rows** (incl. cross-system duplicates) | `3,702` duplicate rows (`1.09%`) | **Critical** | Only `1,133` were exact raw string duplicates; **`2,569`** were cross-system / spelling / timezone-format duplicates (e.g., same `order_id` logged once in `app`/IST/`mumbai` and once in `legacy_pos`/UTC/`Mumbai`). Verified 0 conflicting business fields across all 3,702 duplicate IDs after standardizing. Removed all `3,702`. |
| 3 | **City spelling & whitespace inconsistencies** | `102,359` rows standardized (`13 → 4` cities) | **High** | Trimmed whitespace, lowercased, and mapped aliases (`Bangalore`/`BLR`/`bengaluru ` → `Bengaluru`, `Bombay`/`mumbai` → `Mumbai`, `Gurgaon`/`gurugram` → `Gurugram`, `Hyd`/`hyderabad ` → `Hyderabad`). Zero unmapped cities; 0 mismatches vs store/rider tables. |
| 4 | **QA / Test orders mixed in production table** | `917` raw rows (`900` unique after dedup) | **High** | All flagged `is_test = True`, `customer_id = 'C_TEST_QA'`, `order_id` starting with `T`. Included all `171` raw rows with `discount > gmv` (`gmv = ₹1.00`). Excluded all test rows. |
| 5 | **Refund timestamp lag (+6.0 hours)** | `10,005` unique refund rows | **Critical** | Every `REFUNDED` row (`<order_id>-R`) is stamped **exactly 6.0 hours after delivery**. Using the refund row's own timestamp would misclassify **4,303** refunds across Night vs Day and **33** refunds across the launch boundary (`2026-09-28`). All refunds are joined to their parent `order_id` to inherit true order timing, city, and period. |
| 6 | **Missing values (structural, not corrupt)** | `promo_code`: 280,899; `delivered_minutes`: 18,921 | **Info** | `promo_code` is blank when no promo was used. `delivered_minutes` is null exclusively for `CANCELLED` (8,793) and `REFUNDED` (10,128) rows; **0 nulls** on `DELIVERED` rows. |

---

## 2. Step-by-Step Row Reconciliation

| Step | Action | Rows In | Rows Out | Rows Removed / Changed |
|---|---|---:|---:|---:|
| Raw | Load `data/raw/orders.csv` | — | `340,249` | — |
| 1 | Standardize city names (13 → 4) & cast dtypes | `340,249` | `340,249` | `102,359` city strings fixed |
| 2 | Convert `legacy_pos` UTC timestamps to IST (+05:30) | `340,249` | `340,249` | `102,224` timestamps shifted |
| 3 | Deduplicate by `order_id` (0 conflicts verified) | `340,249` | `336,547` | **`−3,702`** duplicates |
| 4 | Exclude test orders (`is_test = True`) | `336,547` | `335,647` | **`−900`** unique test rows |
| 5 | Preserve non-test rows (link `-R` refunds to parent) | `335,647` | `335,647` | `316,981` delivered / `10,005` refunded / `8,661` cancelled |
| 6 | Build delivered-order KPI table (`orders_delivered`) | `335,647` | `316,981` | Refunds joined via `order_id` |

### Duplicate Breakdown (`3,702` total removed)
- **By detection method:** `1,133` exact string duplicates + `2,569` cross-system / spelling / timezone-format duplicates.
- **By status:** `3,477` `DELIVERED`, `123` `REFUNDED`, `102` `CANCELLED`.
- **By test flag:** `3,685` non-test, `17` test (`16` delivered, `1` cancelled).
- **Note on order of operations:** Deduplicating *before* test removal removes `3,702` duplicate rows (and `900` unique test rows). Filtering test orders *first* would remove `917` raw test rows and `3,685` non-test duplicate rows — yielding the exact same `335,647` clean rows.

---

## 3. Raw City Spelling Distribution

| Canonical City | Raw Variants & Counts | Raw Total |
|---|---|---:|
| **Bengaluru** | `'Bengaluru'` (80,300), `'bengaluru '` (11,624), `'Bangalore'` (11,578), `'BLR'` (11,501) | `115,003` |
| **Mumbai** | `'Mumbai'` (72,839), `'Bombay'` (15,687), `'mumbai'` (15,577) | `104,103` |
| **Gurugram** | `'Gurugram'` (42,640), `'Gurgaon'` (9,228), `'gurugram'` (9,088) | `60,956` |
| **Hyderabad** | `'Hyderabad'` (42,111), `'hyderabad '` (9,041), `'Hyd'` (9,035) | `60,187` |
| **Total** | **13 raw variants → 4 canonical cities** | **`340,249`** |

---

## 4. Timestamp & Timezone Verification

- **Trailing `'Z'` check:** `102,224` raw rows end in `'Z'`; `102,224` raw rows have `source_system = 'legacy_pos'` (100% agreement).
- **Empirical hour-distribution proof:** After converting `legacy_pos` from UTC to IST (+05:30), its hourly order profile aligns identically with `app` (peak at 19:00–20:00 IST, zero delivered orders in 04:00–05:59 IST, night orders exclusively in 00:00–03:59 IST).
- **Delivered date span:** `2026-08-03 06:00:31 IST` to `2026-11-22 23:59:33 IST` — exact 112 calendar days (16 full weeks). Night delivery launched at Week 9 (`2026-09-28 00:00:00 IST`) — 56 days / 8 weeks post-launch.

---

## 5. Dimension Tables & Referential Integrity

| Table | Rows | Primary Key Unique | Missing Values | Status |
|---|---:|---|---|---|
| `customers.csv` | `42,000` | Yes (`customer_id`) | 0 | Clean (4 canonical cities) |
| `stores.csv` | `28` | Yes (`store_id`) | 0 | Clean (16 night-enabled, 12 day-only) |
| `riders.csv` | `240` | Yes (`rider_id`) | 0 | Clean (60 per city) |
| `experiment_assignment.csv` | `42,000` | Yes (`customer_id`) | 0 | Clean (1:1 with `customers.csv`; `21,098` free_delivery, `20,902` control) |
| `cost_rider_by_hour.csv` | `24` | Yes (`hour`) | 0 | Clean (hours 0–23 covered) |

**Post-cleaning FK & Consistency Checks (all passed = 0 errors):**
- Orders missing `customer_id` FK: `0` (all 917 raw mismatches were `C_TEST_QA`)
- Orders missing `store_id` / `rider_id` FK: `0` / `0`
- Order city vs store city / rider city mismatch: `0` / `0`
- Unmatched refund rows: `0` (`66` full refunds, `9,939` partial refunds; total refunded GMV = `₹3,374,553.45` across all 16 weeks)
- Non-test rows with `discount > gmv`: `0`
- Store-nights since launch: `16 stores × 56 nights = 896` (0 zero-order store-nights; order count range 10–66, median 31/store-night).
