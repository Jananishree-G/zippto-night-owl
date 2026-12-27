-- =============================================================================
-- 01_data_quality_checks.sql
-- Zippto Night Owl — Data Quality & Cleaning Validation Queries (DuckDB SQL)
-- =============================================================================

-- DQ1: Raw table summary counts
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS distinct_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_id_rows,
    SUM(CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END) AS rows_ending_in_z,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS legacy_pos_rows,
    SUM(CASE WHEN is_test THEN 1 ELSE 0 END) AS raw_test_rows,
    COUNT(DISTINCT city) AS raw_city_variants
FROM raw_orders;

-- DQ2: Raw status breakdown
SELECT status, COUNT(*) AS raw_rows
FROM raw_orders
GROUP BY status
ORDER BY raw_rows DESC;

-- DQ3: Raw city spelling variants
SELECT city, COUNT(*) AS raw_rows
FROM raw_orders
GROUP BY city
ORDER BY raw_rows DESC;

-- DQ4: Verify 1:1 alignment between trailing 'Z' and source_system = 'legacy_pos'
SELECT
    source_system,
    CASE WHEN created_at LIKE '%Z' THEN 'ends_with_Z (UTC)' ELSE 'no_Z (IST)' END AS timestamp_format,
    COUNT(*) AS row_count
FROM raw_orders
GROUP BY 1, 2
ORDER BY 1, 2;

-- DQ5: Clean table referential integrity checks (expect 0 for every orphan count)
SELECT
    SUM(CASE WHEN c.customer_id IS NULL THEN 1 ELSE 0 END) AS missing_customer_fk,
    SUM(CASE WHEN s.store_id IS NULL THEN 1 ELSE 0 END) AS missing_store_fk,
    SUM(CASE WHEN r.rider_id IS NULL THEN 1 ELSE 0 END) AS missing_rider_fk,
    SUM(CASE WHEN o.city <> s.city THEN 1 ELSE 0 END) AS order_store_city_mismatch,
    SUM(CASE WHEN o.city <> r.city THEN 1 ELSE 0 END) AS order_rider_city_mismatch
FROM orders_clean o
LEFT JOIN customers c ON o.customer_id = c.customer_id
LEFT JOIN stores s ON o.store_id = s.store_id
LEFT JOIN riders r ON o.rider_id = r.rider_id;

-- DQ6: Verify refund rows match parent delivered orders and check +6h timestamp lag impact
SELECT
    COUNT(*) AS unique_refund_rows,
    SUM(CASE WHEN orig_created_at_ist IS NULL THEN 1 ELSE 0 END) AS unmatched_refunds,
    SUM(CASE WHEN is_night <> orig_is_night THEN 1 ELSE 0 END) AS night_day_misclassified_if_own_ts,
    SUM(CASE WHEN since_launch <> orig_since_launch THEN 1 ELSE 0 END) AS launch_misclassified_if_own_ts,
    ROUND(MEDIAN(refund_delay_hours), 2) AS median_refund_delay_hours,
    ROUND(-SUM(gmv), 2) AS total_refunded_gmv_inr
FROM orders_refunds;

-- DQ7: Check non-test anomalies (expect 0 for all)
SELECT
    SUM(CASE WHEN status <> 'REFUNDED' AND discount > gmv THEN 1 ELSE 0 END) AS discount_gt_gmv_non_test,
    SUM(CASE WHEN status = 'DELIVERED' AND delivered_minutes IS NULL THEN 1 ELSE 0 END) AS delivered_missing_mins,
    SUM(CASE WHEN status <> 'REFUNDED' AND gmv <= 0 THEN 1 ELSE 0 END) AS non_refund_non_positive_gmv,
    SUM(CASE WHEN status = 'REFUNDED' AND gmv >= 0 THEN 1 ELSE 0 END) AS refund_non_negative_gmv
FROM orders_clean;

-- DQ8: Verify store-nights completeness since launch (16 stores x 56 nights = 896)
SELECT
    COUNT(*) AS total_store_nights,
    COUNT(DISTINCT store_id) AS night_enabled_stores,
    COUNT(DISTINCT order_date_ist) AS nights_since_launch,
    SUM(CASE WHEN is_zero_order_store_night THEN 1 ELSE 0 END) AS zero_order_store_nights,
    MIN(night_orders) AS min_orders_per_store_night,
    MEDIAN(night_orders) AS median_orders_per_store_night,
    MAX(night_orders) AS max_orders_per_store_night,
    ROUND(SUM(night_store_cost_inr), 2) AS total_night_store_cost_inr
FROM store_nights;
