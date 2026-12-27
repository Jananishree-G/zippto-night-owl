-- =============================================================================
-- 04_city_and_hourly_analysis.sql
-- Zippto Night Owl — City, SLA, Promo, and 16-Week Trend Analysis
-- =============================================================================

-- CH1: City x Period summary since launch
SELECT
    city,
    period,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_gmv_abs), 2) AS refunded_gmv_inr,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
    ROUND(AVG(gmv), 2) AS aov_gmv,
    ROUND(100.0 * SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct,
    ROUND(100.0 * SUM(refund_gmv_abs) / SUM(gmv), 2) AS refund_rate_gmv_pct,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY 1, 2
ORDER BY 1, 2 DESC;

-- CH2: Weekly order volume, GMV, and CM trend across all 16 weeks
SELECT
    week_num,
    MIN(order_date_ist) AS week_start,
    MAX(order_date_ist) AS week_end,
    COUNT(*) AS total_orders,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr,
    ROUND(SUM(CASE WHEN is_night THEN contribution_margin ELSE 0 END), 2) AS night_cm_inr,
    ROUND(SUM(CASE WHEN NOT is_night THEN contribution_margin ELSE 0 END), 2) AS day_cm_inr
FROM orders_delivered
GROUP BY week_num
ORDER BY week_num;

-- CH3: Promo code impact (since launch)
SELECT
    period,
    COALESCE(promo_code, 'NONE') AS promo_code,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv,
    ROUND(AVG(discount), 2) AS avg_discount,
    ROUND(AVG(net_revenue), 2) AS net_rev_per_order,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY 1, 2
ORDER BY 1 DESC, orders DESC;

-- CH4: On-time delivery SLA by hour (since launch)
SELECT
    order_hour_ist AS hour_ist,
    period,
    COUNT(*) AS orders,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min,
    ROUND(100.0 * SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) / COUNT(*), 2) AS on_time_pct,
    ROUND(100.0 * SUM(refund_gmv_abs) / SUM(gmv), 2) AS refund_rate_gmv_pct
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY 1, 2
ORDER BY 1;
