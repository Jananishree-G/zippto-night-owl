# Data Dictionary — Zippto Night Owl

This document describes every raw source file in `data/raw/` (read-only), the primary/foreign-key relationships, and the engineered analytical columns created in `data/processed/`.

## 1. Entity Relationship Overview

```text
customers (customer_id PK) ──1:1── experiment_assignment (customer_id PK/FK)
         │
         │ 1:N
         ▼
orders (order_id PK after dedup) ──N:1── stores (store_id PK)
         │                        ──N:1── riders (rider_id PK)
         │                        ──N:1── cost_rider_by_hour (hour PK = order_hour_ist)
         │
         └──1:0..1── orders_refunds (orig_order_id FK -> orders.order_id, PK = order_id ending '-R')
```

> **Note:** After removing the 917 raw test rows (`customer_id = 'C_TEST_QA'`), referential integrity is **100%** across all foreign keys (`customer_id`, `store_id`, `rider_id`, `hour`).

---

## 2. Raw Tables (`data/raw/`)

### 2.1 `orders.csv` (340,249 raw rows × 15 columns)

| Column | Raw Type | Description | Key / Notes |
|---|---|---|---|
| `order_id` | string | Unique order identifier (`Oxxxxxxx`). Refund rows append `-R` (`Oxxxxxxx-R`); test orders start with `T`. | Primary key *after* deduplication |
| `customer_id` | string | Customer placing the order (`Cxxxxxx`). Test orders use `C_TEST_QA`. | FK → `customers.customer_id` |
| `store_id` | string | Fulfilling dark store (`SBEN00`–`SHYD06`). | FK → `stores.store_id` |
| `rider_id` | string | Assigned delivery rider (`RBEN000`–`RHYD059`). | FK → `riders.rider_id` |
| `city` | string | City name in raw source formatting (13 variants for 4 canonical cities). | Standardized during cleaning |
| `created_at` | string | Order/refund creation timestamp. **UTC (`YYYY-MM-DDTHH:MM:SSZ`)** when `source_system = 'legacy_pos'`; **IST (`YYYY-MM-DD HH:MM:SS`)** when `source_system = 'app'`. | Converted to IST (`created_at_ist`) |
| `source_system` | string | Source platform: `app` (238,025 rows, IST) or `legacy_pos` (102,224 rows, UTC). | Controls timezone conversion |
| `status` | string | `DELIVERED` (321,328), `REFUNDED` (10,128), `CANCELLED` (8,793). | Refunds kept as separate negative rows |
| `gmv` | float | Gross Merchandise Value in INR. Positive for orders; negative for `REFUNDED` rows. | ₹1.00–₹4,088.40 (non-refund raw) |
| `discount` | float | Promo discount applied in INR. Always `0.0` on `REFUNDED` rows. | Max ₹75.00; 171 raw test rows had `discount > gmv` |
| `delivery_fee` | float | Delivery fee charged to customer in INR (`0.0`, `15.0`, or `25.0`). Always `0.0` on `REFUNDED`. | Day: ₹15; Night control: ₹25; Night free-delivery: ₹0 |
| `promo_code` | string (nullable) | `SAVE15` (day), `NIGHT15` (night), or blank/null (no promo). | Null = no promo applied (280,899 raw) |
| `promised_minutes` | int | SLA delivery promise (`10` for day orders, `15` for night orders). | Used for on-time % calculation |
| `delivered_minutes` | float (nullable) | Actual delivery duration in minutes. Null for `CANCELLED` and `REFUNDED` rows. | Zero nulls for `DELIVERED` rows |
| `is_test` | bool | QA/test order flag (`True` = 917 raw rows, `False` = 339,332 raw rows). | Excluded from analysis |

### 2.2 `customers.csv` (42,000 rows × 3 columns)

| Column | Type | Description |
|---|---|---|
| `customer_id` | string (PK) | Unique customer ID (`C000000`–`C041999`). |
| `city` | string | Canonical home city (4 cities, clean). |
| `signup_date` | date | Customer signup date (`2025-06-30` to `2026-08-03`). |

### 2.3 `stores.csv` (28 rows × 3 columns)

| Column | Type | Description |
|---|---|---|
| `store_id` | string (PK) | Unique store identifier (7 stores per city × 4 cities = 28). |
| `city` | string | Canonical city name. |
| `night_enabled` | bool | `True` for 16 stores (4 per city) open 00:00–04:00 IST since launch; `False` for 12 day-only stores. |

### 2.4 `riders.csv` (240 rows × 2 columns)

| Column | Type | Description |
|---|---|---|
| `rider_id` | string (PK) | Unique rider ID (60 riders per city × 4 cities = 240). |
| `city` | string | Canonical city name. |

### 2.5 `experiment_assignment.csv` (42,000 rows × 3 columns)

| Column | Type | Description |
|---|---|---|
| `customer_id` | string (PK/FK) | 1:1 with `customers.csv` (all 42,000 customers assigned). |
| `experiment_group` | string | Randomized treatment arm: `free_delivery` (21,098) or `control` (20,902). |
| `assigned_at` | date | Assignment date (`2026-09-28` for all customers — launch day). |

### 2.6 `cost_rider_by_hour.csv` (24 rows × 2 columns)

| Column | Type | Description |
|---|---|---|
| `hour` | int (PK) | Hour of day in IST (0–23). |
| `rider_cost_per_order` | float | Rider payout per delivered order: ₹58 (00–03), ₹42 (04–05, 22–23), ₹34 (06–21). |

### 2.7 `cost_sheet.json`

| Parameter | Value | Description |
|---|---|---|
| `gross_margin_on_goods` | `0.22` (22%) | Applied to `(GMV - discount)` to compute goods gross profit. |
| `packaging_cost_per_order` | `7.0` (₹7.00) | Fixed packaging cost per delivered order. |
| `night_store_cost_per_store_per_night_inr` | `2300.0` (₹2,300) | Fixed operating cost per night-enabled store per night (00:00–04:00 IST) since launch, spread over that store-night's orders. |

---

## 3. Engineered Analytical Columns (`data/processed/orders_delivered.parquet`)

| Column | Formula / Rule | Purpose |
|---|---|---|
| `city_raw` | Original `city` string before mapping | Auditability |
| `created_at_raw` | Original timestamp string before conversion | Auditability |
| `was_utc` | `True` if `source_system == 'legacy_pos'` (and trailing `'Z'`) | Tracks UTC→IST conversions |
| `created_at_ist` | Naive IST timestamp (`UTC + 05:30` for `legacy_pos`; unchanged for `app`) | Consistent business clock |
| `order_hour_ist` | `hour(created_at_ist)` (0–23) | Night/day & rider cost join |
| `order_date_ist` | `date(created_at_ist)` | Daily & store-night grouping |
| `week_num` | Weeks 1–16 starting `2026-08-03` (launch = Week 9, `2026-09-28`) | Weekly trend analysis |
| `is_night` | `0 <= order_hour_ist < 4` (00:00–03:59:59 IST) | Night vs Day classification |
| `since_launch` | `created_at_ist >= '2026-09-28 00:00:00'` IST | Post-launch filter (Weeks 9–16) |
| `is_on_time` | `delivered_minutes <= promised_minutes` | SLA metric (Q5) |
| `refund_gmv` | Sum of linked `-R` refund row `gmv` (negative or 0) | Net GMV & refund rate |
| `refund_gmv_abs` | `-refund_gmv` (positive or 0) | Refund rate numerator (Q9) |
| `net_gmv` | `gmv + refund_gmv` (equals `GMV - refunded GMV`) | Net GMV (Q2) |
| `night_store_cost_alloc` | `₹2,300 / store_night_orders` for night orders since launch; else `0` | Store fixed cost allocation |
| `net_revenue` | `0.22 * (gmv - discount) + delivery_fee` | Exact `cost_sheet.json` formula |
| `total_cost` | `rider_cost_per_order + packaging_cost + night_store_cost_alloc` | Total cost per order |
| `contribution_margin` | `net_revenue - total_cost` | Primary CM metric (Q6, Q7) |
| `contribution_margin_after_refunds` | `contribution_margin - 0.22 * refund_gmv_abs` | Sensitivity metric accounting for refunded goods margin |
