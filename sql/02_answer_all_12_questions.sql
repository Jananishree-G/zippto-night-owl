-- =============================================================================
-- 02_answer_all_12_questions.sql
-- Zippto Night Owl — Executable SQL Queries for All 12 Mandatory Questions
-- Engine: DuckDB SQL
--
-- Definitions:
--   Night        = orders placed from 00:00:00 to 03:59:59 IST (hour 0, 1, 2, 3)
--   Day          = all other hours (hour 4..23 IST)
--   Since launch = placed on or after 2026-09-28 00:00:00 IST (Weeks 9–16)
--   Refunds      = separate negative rows linked by orig_order_id (status='REFUNDED')
--
-- NOTE: Queries Q1–Q9 and Q12 compute metrics independently from orders_clean,
-- stores, cost_rider_by_hour, cost_params, and experiment_assignment (without
-- reading pre-computed Python margin columns) to cross-verify Python logic.
-- =============================================================================

-- Q01: How many delivered orders are there after cleaning (all 16 weeks)?
SELECT
    COUNT(*) AS delivered_orders_all_16_weeks
FROM orders_clean
WHERE status = 'DELIVERED'
  AND NOT is_test;

-- Q02: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
WITH delivered AS (
    SELECT order_id, city, gmv
    FROM orders_clean
    WHERE status = 'DELIVERED'
      AND NOT is_test
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
),
refunds_by_order AS (
    SELECT
        REGEXP_REPLACE(order_id, '-R$', '') AS order_id,
        SUM(gmv) AS refund_gmv  -- negative
    FROM orders_clean
    WHERE status = 'REFUNDED'
      AND NOT is_test
    GROUP BY 1
)
SELECT
    RANK() OVER (ORDER BY SUM(d.gmv + COALESCE(r.refund_gmv, 0.0)) DESC) AS city_rank,
    d.city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(d.gmv), 2) AS gross_gmv_inr,
    ROUND(-SUM(COALESCE(r.refund_gmv, 0.0)), 2) AS refunded_gmv_inr,
    ROUND(SUM(d.gmv + COALESCE(r.refund_gmv, 0.0)), 2) AS net_gmv_inr
FROM delivered d
LEFT JOIN refunds_by_order r ON d.order_id = r.order_id
GROUP BY d.city
ORDER BY city_rank;

-- Q03: What share of orders since launch are night orders (%)?
SELECT
    COUNT(*) AS total_delivered_since_launch,
    SUM(CASE WHEN EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3 THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN EXTRACT(HOUR FROM created_at_ist) >= 4 THEN 1 ELSE 0 END) AS day_orders,
    ROUND(
        100.0 * SUM(CASE WHEN EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3 THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS night_order_share_pct
FROM orders_clean
WHERE status = 'DELIVERED'
  AND NOT is_test
  AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00';

-- Q04: What is the average order value (GMV) of night orders and of day orders since launch?
SELECT
    CASE WHEN EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS period,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(AVG(gmv), 2) AS aov_gmv_inr,
    ROUND(MEDIAN(gmv), 2) AS median_gmv_inr
FROM orders_clean
WHERE status = 'DELIVERED'
  AND NOT is_test
  AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY 1
ORDER BY 1 DESC;

-- Q05: What is the on-time % (delivered within promised minutes) for night and day orders since launch?
SELECT
    CASE WHEN EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS period,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(
        100.0 * SUM(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END) / COUNT(*),
        2
    ) AS on_time_pct,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_minutes,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_minutes
FROM orders_clean
WHERE status = 'DELIVERED'
  AND NOT is_test
  AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY 1
ORDER BY 1 DESC;

-- Q06: What is the contribution margin per order for night and day orders since launch?
-- Includes ALL night-enabled store-nights (even zero-order store-nights) via store_id x calendar date spine.
WITH launch_dates AS (
    SELECT CAST(dt AS DATE) AS night_date
    FROM generate_series(
        DATE '2026-09-28',
        (SELECT CAST(MAX(created_at_ist) AS DATE) FROM orders_clean WHERE status = 'DELIVERED' AND NOT is_test),
        INTERVAL 1 DAY
    ) AS t(dt)
),
store_night_spine AS (
    SELECT s.store_id, s.city, d.night_date
    FROM stores s
    CROSS JOIN launch_dates d
    WHERE s.night_enabled = TRUE
),
delivered_since_launch AS (
    SELECT
        o.order_id,
        o.store_id,
        o.city,
        CAST(o.created_at_ist AS DATE) AS order_date,
        CAST(EXTRACT(HOUR FROM o.created_at_ist) AS INTEGER) AS order_hour_ist,
        CASE WHEN EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS period,
        o.gmv,
        o.discount,
        o.delivery_fee
    FROM orders_clean o
    WHERE o.status = 'DELIVERED'
      AND NOT o.is_test
      AND o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
),
night_store_cost_total AS (
    SELECT
        COUNT(*) * (SELECT night_store_cost_per_store_per_night_inr FROM cost_params) AS total_night_store_cost
    FROM store_night_spine
),
order_pnl AS (
    SELECT
        d.period,
        d.gmv,
        d.discount,
        d.delivery_fee,
        p.gross_margin_on_goods * (d.gmv - d.discount) + d.delivery_fee AS net_revenue,
        rc.rider_cost_per_order AS rider_cost,
        p.packaging_cost_per_order AS packaging_cost
    FROM delivered_since_launch d
    JOIN cost_rider_by_hour rc ON d.order_hour_ist = rc.hour
    CROSS JOIN cost_params p
)
SELECT
    o.period,
    COUNT(*) AS orders,
    ROUND(AVG(o.net_revenue), 2) AS net_revenue_per_order,
    ROUND(AVG(o.rider_cost), 2) AS rider_cost_per_order,
    ROUND(AVG(o.packaging_cost), 2) AS packaging_cost_per_order,
    ROUND(
        CASE WHEN o.period = 'Night' THEN (SELECT total_night_store_cost FROM night_store_cost_total) / COUNT(*) ELSE 0.0 END,
        2
    ) AS night_store_cost_per_order,
    ROUND(
        (SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost)
         - CASE WHEN o.period = 'Night' THEN (SELECT total_night_store_cost FROM night_store_cost_total) ELSE 0.0 END)
        / COUNT(*),
        2
    ) AS contribution_margin_per_order,
    ROUND(
        SUM(o.net_revenue) - SUM(o.rider_cost) - SUM(o.packaging_cost)
        - CASE WHEN o.period = 'Night' THEN (SELECT total_night_store_cost FROM night_store_cost_total) ELSE 0.0 END,
        2
    ) AS total_contribution_inr
FROM order_pnl o
GROUP BY o.period
ORDER BY o.period DESC;

-- Q07: Which city has the most negative contribution margin per night order?
WITH launch_dates AS (
    SELECT CAST(dt AS DATE) AS night_date
    FROM generate_series(
        DATE '2026-09-28',
        (SELECT CAST(MAX(created_at_ist) AS DATE) FROM orders_clean WHERE status = 'DELIVERED' AND NOT is_test),
        INTERVAL 1 DAY
    ) AS t(dt)
),
city_store_nights AS (
    SELECT
        s.city,
        COUNT(*) AS store_nights,
        COUNT(*) * (SELECT night_store_cost_per_store_per_night_inr FROM cost_params) AS total_store_cost
    FROM stores s
    CROSS JOIN launch_dates d
    WHERE s.night_enabled = TRUE
    GROUP BY s.city
),
night_orders AS (
    SELECT
        o.city,
        p.gross_margin_on_goods * (o.gmv - o.discount) + o.delivery_fee AS net_revenue,
        rc.rider_cost_per_order AS rider_cost,
        p.packaging_cost_per_order AS packaging_cost
    FROM orders_clean o
    JOIN cost_rider_by_hour rc ON CAST(EXTRACT(HOUR FROM o.created_at_ist) AS INTEGER) = rc.hour
    CROSS JOIN cost_params p
    WHERE o.status = 'DELIVERED'
      AND NOT o.is_test
      AND o.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM o.created_at_ist) BETWEEN 0 AND 3
)
SELECT
    n.city,
    COUNT(*) AS night_orders,
    csn.store_nights,
    ROUND(AVG(n.net_revenue), 2) AS net_rev_per_order,
    ROUND(AVG(n.rider_cost), 2) AS rider_cost_per_order,
    ROUND(AVG(n.packaging_cost), 2) AS pkg_cost_per_order,
    ROUND(csn.total_store_cost / COUNT(*), 2) AS store_cost_per_order,
    ROUND(
        (SUM(n.net_revenue) - SUM(n.rider_cost) - SUM(n.packaging_cost) - csn.total_store_cost) / COUNT(*),
        2
    ) AS cm_per_night_order,
    ROUND(
        SUM(n.net_revenue) - SUM(n.rider_cost) - SUM(n.packaging_cost) - csn.total_store_cost,
        2
    ) AS total_night_cm_inr
FROM night_orders n
JOIN city_store_nights csn ON n.city = csn.city
GROUP BY n.city, csn.store_nights, csn.total_store_cost
ORDER BY cm_per_night_order ASC;

-- Q08: What is the night repeat rate (of customers with >=1 night order since launch, % with >=2)?
WITH cust_night_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM orders_clean
    WHERE status = 'DELIVERED'
      AND NOT is_test
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    SUM(CASE WHEN night_order_count = 1 THEN 1 ELSE 0 END) AS one_time_night_customers,
    ROUND(100.0 * SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night_orders;

-- Q09: What is the refund rate (refunded GMV as % of GMV) for night and day orders since launch?
-- Refunds are linked to parent delivered order_id so refund +6h lag never misclassifies Night vs Day.
WITH delivered AS (
    SELECT
        order_id,
        CASE WHEN EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS period,
        gmv
    FROM orders_clean
    WHERE status = 'DELIVERED'
      AND NOT is_test
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
),
refunds_by_order AS (
    SELECT
        REGEXP_REPLACE(order_id, '-R$', '') AS order_id,
        SUM(gmv) AS refund_gmv  -- negative
    FROM orders_clean
    WHERE status = 'REFUNDED'
      AND NOT is_test
    GROUP BY 1
)
SELECT
    d.period,
    COUNT(*) AS delivered_orders,
    SUM(CASE WHEN r.refund_gmv IS NOT NULL THEN 1 ELSE 0 END) AS refunded_orders,
    ROUND(SUM(d.gmv), 2) AS gross_gmv_inr,
    ROUND(-SUM(COALESCE(r.refund_gmv, 0.0)), 2) AS refunded_gmv_inr,
    ROUND(100.0 * (-SUM(COALESCE(r.refund_gmv, 0.0))) / SUM(d.gmv), 2) AS refund_rate_gmv_pct,
    ROUND(100.0 * SUM(CASE WHEN r.refund_gmv IS NOT NULL THEN 1 ELSE 0 END) / COUNT(*), 2) AS refund_rate_orders_pct
FROM delivered d
LEFT JOIN refunds_by_order r ON d.order_id = r.order_id
GROUP BY d.period
ORDER BY d.period DESC;

-- Q10: How many duplicate order rows did you remove?
-- Note: Cross-system duplicates differ in raw city spelling, source_system, and UTC vs IST format,
-- so deduplication must be done on order_id (not raw string equality).
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed,
    SUM(CASE WHEN NOT is_test THEN 1 ELSE 0 END)
        - COUNT(DISTINCT CASE WHEN NOT is_test THEN order_id END) AS non_test_duplicate_rows_removed,
    SUM(CASE WHEN is_test THEN 1 ELSE 0 END)
        - COUNT(DISTINCT CASE WHEN is_test THEN order_id END) AS test_duplicate_rows_removed
FROM raw_orders;

-- Q11: How many raw rows have timestamps stamped in UTC?
SELECT
    COUNT(*) AS raw_rows_total,
    SUM(CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END) AS raw_utc_rows_by_z_suffix,
    SUM(CASE WHEN source_system = 'legacy_pos' THEN 1 ELSE 0 END) AS raw_utc_rows_by_source_system,
    ROUND(100.0 * SUM(CASE WHEN created_at LIKE '%Z' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_utc_rows
FROM raw_orders;

-- Q12: Experiment — night orders per assigned user (free_delivery vs control) since launch, and % lift.
-- Denominator = ALL assigned users in each group (including users with zero night orders).
WITH night_orders_by_user AS (
    SELECT
        customer_id,
        COUNT(*) AS night_orders
    FROM orders_clean
    WHERE status = 'DELIVERED'
      AND NOT is_test
      AND created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'
      AND EXTRACT(HOUR FROM created_at_ist) BETWEEN 0 AND 3
    GROUP BY customer_id
),
group_stats AS (
    SELECT
        e.experiment_group,
        COUNT(*) AS assigned_users,
        COALESCE(SUM(n.night_orders), 0) AS night_orders,
        SUM(CASE WHEN COALESCE(n.night_orders, 0) > 0 THEN 1 ELSE 0 END) AS users_with_night_order,
        1.0 * COALESCE(SUM(n.night_orders), 0) / COUNT(*) AS night_orders_per_assigned_user
    FROM experiment_assignment e
    LEFT JOIN night_orders_by_user n ON e.customer_id = n.customer_id
    GROUP BY e.experiment_group
)
SELECT
    g.experiment_group,
    g.assigned_users,
    g.night_orders,
    g.users_with_night_order,
    ROUND(100.0 * g.users_with_night_order / g.assigned_users, 2) AS night_conversion_pct,
    ROUND(g.night_orders_per_assigned_user, 4) AS night_orders_per_assigned_user,
    ROUND(
        100.0 * (
            g.night_orders_per_assigned_user
            / MAX(CASE WHEN g.experiment_group = 'control' THEN g.night_orders_per_assigned_user END) OVER ()
            - 1.0
        ),
        2
    ) AS pct_lift_vs_control
FROM group_stats g
ORDER BY g.experiment_group DESC;
