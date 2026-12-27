-- =============================================================================
-- 03_unit_economics.sql
-- Zippto Night Owl — Deep Unit Economics & Profitability Decomposition
-- =============================================================================

-- UE1: Full P&L breakdown (Night vs Day since launch)
SELECT
    period,
    COUNT(*) AS orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_gmv_abs), 2) AS refunded_gmv_inr,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr,
    ROUND(SUM(discount), 2) AS total_discount_inr,
    ROUND(SUM(net_revenue_goods), 2) AS goods_margin_inr,
    ROUND(SUM(delivery_fee), 2) AS delivery_fee_inr,
    ROUND(SUM(net_revenue), 2) AS net_revenue_inr,
    ROUND(SUM(rider_cost_per_order), 2) AS rider_cost_inr,
    ROUND(SUM(packaging_cost), 2) AS packaging_cost_inr,
    ROUND(SUM(night_store_cost_alloc), 2) AS night_store_cost_inr,
    ROUND(SUM(total_cost), 2) AS total_cost_inr,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order_inr,
    ROUND(SUM(contribution_margin_after_refunds), 2) AS total_cm_after_refunds_inr,
    ROUND(AVG(contribution_margin_after_refunds), 2) AS cm_after_refunds_per_order_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY period
ORDER BY period DESC;

-- UE2: Hourly profitability profile (since launch, all active hours)
SELECT
    order_hour_ist AS hour_ist,
    period,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv,
    ROUND(AVG(net_revenue), 2) AS net_rev_per_order,
    ROUND(AVG(rider_cost_per_order), 2) AS rider_cost_per_order,
    ROUND(AVG(packaging_cost), 2) AS pkg_cost_per_order,
    ROUND(AVG(night_store_cost_alloc), 2) AS store_cost_per_order,
    ROUND(AVG(contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = TRUE
GROUP BY 1, 2
ORDER BY 1;

-- UE3: Store-level night profitability (16 night-enabled stores since launch)
SELECT
    d.store_id,
    d.city,
    COUNT(*) AS night_orders,
    COUNT(DISTINCT d.order_date_ist) AS active_nights,
    ROUND(COUNT(*) * 1.0 / 56, 1) AS orders_per_night,
    ROUND(AVG(d.gmv), 2) AS aov_gmv,
    ROUND(AVG(d.net_revenue), 2) AS net_rev_per_order,
    ROUND(AVG(d.rider_cost_per_order), 2) AS rider_cost_per_order,
    ROUND(AVG(d.night_store_cost_alloc), 2) AS store_cost_per_order,
    ROUND(AVG(d.contribution_margin), 2) AS cm_per_order,
    ROUND(SUM(d.contribution_margin), 2) AS total_cm_inr
FROM orders_delivered d
WHERE d.since_launch = TRUE
  AND d.is_night = TRUE
GROUP BY 1, 2
ORDER BY cm_per_order ASC;

-- UE4: Store-night breakeven check (Contribution BEFORE fixed store cost vs fixed ₹2,300/night)
SELECT
    city,
    COUNT(*) AS night_orders,
    ROUND(AVG(net_revenue - rider_cost_per_order - packaging_cost), 2) AS unit_cm_before_store_cost,
    ROUND(AVG(night_store_cost_alloc), 2) AS store_cost_per_order,
    ROUND(AVG(contribution_margin), 2) AS full_cm_per_order,
    ROUND(
        CASE
            WHEN AVG(net_revenue - rider_cost_per_order - packaging_cost) > 0
            THEN 2300.0 / AVG(net_revenue - rider_cost_per_order - packaging_cost)
            ELSE NULL
        END,
        1
    ) AS breakeven_orders_per_store_night
FROM orders_delivered
WHERE since_launch = TRUE
  AND is_night = TRUE
GROUP BY city
ORDER BY full_cm_per_order ASC;

-- UE5: Night CM by experiment group (unit economics with vs without free delivery)
SELECT
    experiment_group,
    COUNT(*) AS night_orders,
    ROUND(AVG(gmv), 2) AS aov_gmv,
    ROUND(AVG(discount), 2) AS avg_discount,
    ROUND(AVG(delivery_fee), 2) AS avg_delivery_fee,
    ROUND(AVG(net_revenue), 2) AS net_rev_per_order,
    ROUND(AVG(rider_cost_per_order + packaging_cost), 2) AS var_cost_per_order,
    ROUND(AVG(net_revenue - rider_cost_per_order - packaging_cost), 2) AS cm_before_store_cost,
    ROUND(AVG(contribution_margin), 2) AS cm_after_store_cost,
    ROUND(SUM(contribution_margin), 2) AS total_cm_inr
FROM orders_delivered
WHERE since_launch = TRUE
  AND is_night = TRUE
GROUP BY experiment_group
ORDER BY experiment_group DESC;
