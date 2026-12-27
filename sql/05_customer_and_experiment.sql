-- =============================================================================
-- 05_customer_and_experiment.sql
-- Zippto Night Owl — Customer Behaviour & Free-Delivery Experiment Analysis
-- =============================================================================

-- CE1: Night order frequency distribution (customers with >=1 night order since launch)
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    CASE
        WHEN night_orders = 1 THEN '1 order'
        WHEN night_orders = 2 THEN '2 orders'
        WHEN night_orders = 3 THEN '3 orders'
        WHEN night_orders BETWEEN 4 AND 5 THEN '4–5 orders'
        ELSE '6+ orders'
    END AS frequency_bucket,
    COUNT(*) AS customers,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS pct_of_night_customers,
    SUM(night_orders) AS total_night_orders,
    ROUND(100.0 * SUM(night_orders) / SUM(SUM(night_orders)) OVER (), 2) AS pct_of_night_orders
FROM cust_night
GROUP BY 1
ORDER BY MIN(night_orders);

-- CE2: Randomization balance check — pre-launch behaviour & city mix across groups
WITH pre_launch AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_orders,
        SUM(gmv) AS pre_gmv
    FROM orders_delivered
    WHERE since_launch = FALSE
    GROUP BY customer_id
)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_of_users_pct,
    ROUND(AVG(COALESCE(p.pre_orders, 0)), 4) AS pre_orders_per_user,
    ROUND(AVG(COALESCE(p.pre_gmv, 0.0)), 2) AS pre_gmv_per_user,
    ROUND(100.0 * SUM(CASE WHEN c.city = 'Bengaluru' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_bengaluru,
    ROUND(100.0 * SUM(CASE WHEN c.city = 'Mumbai' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_mumbai,
    ROUND(100.0 * SUM(CASE WHEN c.city = 'Gurugram' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_gurugram,
    ROUND(100.0 * SUM(CASE WHEN c.city = 'Hyderabad' THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_hyderabad
FROM experiment_assignment e
JOIN customers c ON e.customer_id = c.customer_id
LEFT JOIN pre_launch p ON e.customer_id = p.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;

-- CE3: Experiment ITT user-level summary (night & day since launch)
WITH post_orders AS (
    SELECT
        customer_id,
        SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
        SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders,
        SUM(CASE WHEN is_night THEN gmv ELSE 0 END) AS night_gmv,
        SUM(CASE WHEN is_night THEN net_revenue ELSE 0 END) AS night_net_revenue,
        SUM(CASE WHEN is_night THEN contribution_margin ELSE 0 END) AS night_cm,
        SUM(contribution_margin) AS total_cm
    FROM orders_delivered
    WHERE since_launch = TRUE
    GROUP BY customer_id
)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    COALESCE(SUM(p.night_orders), 0) AS total_night_orders,
    ROUND(AVG(COALESCE(p.night_orders, 0)), 4) AS night_orders_per_user,
    ROUND(AVG(COALESCE(p.day_orders, 0)), 4) AS day_orders_per_user,
    ROUND(AVG(COALESCE(p.night_gmv, 0.0)), 2) AS night_gmv_per_user,
    ROUND(AVG(COALESCE(p.night_net_revenue, 0.0)), 2) AS night_net_rev_per_user,
    ROUND(AVG(COALESCE(p.night_cm, 0.0)), 2) AS night_cm_per_user,
    ROUND(AVG(COALESCE(p.total_cm, 0.0)), 2) AS total_cm_per_user,
    ROUND(100.0 * SUM(CASE WHEN COALESCE(p.night_orders, 0) >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS pct_users_2plus_night
FROM experiment_assignment e
LEFT JOIN post_orders p ON e.customer_id = p.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;

-- CE4: Experiment lift stratified by city
WITH night_by_user AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM orders_delivered
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    c.city,
    e.experiment_group,
    COUNT(*) AS assigned_users,
    COALESCE(SUM(n.night_orders), 0) AS night_orders,
    ROUND(AVG(COALESCE(n.night_orders, 0)), 4) AS night_orders_per_user
FROM experiment_assignment e
JOIN customers c ON e.customer_id = c.customer_id
LEFT JOIN night_by_user n ON e.customer_id = n.customer_id
GROUP BY 1, 2
ORDER BY 1, 2 DESC;

-- CE5: Observational comparison — Daytime behaviour of Night customers vs Day-only customers
-- WARNING: Observational association, NOT causal!
WITH cust_flags AS (
    SELECT
        customer_id,
        MAX(CASE WHEN is_night THEN 1 ELSE 0 END) AS is_night_customer,
        SUM(CASE WHEN NOT is_night THEN 1 ELSE 0 END) AS day_orders_post,
        SUM(CASE WHEN NOT is_night THEN gmv ELSE 0 END) AS day_gmv_post
    FROM orders_delivered
    WHERE since_launch = TRUE
    GROUP BY customer_id
),
pre_day AS (
    SELECT
        customer_id,
        COUNT(*) AS day_orders_pre,
        SUM(gmv) AS day_gmv_pre
    FROM orders_delivered
    WHERE since_launch = FALSE
    GROUP BY customer_id
)
SELECT
    CASE WHEN COALESCE(f.is_night_customer, 0) = 1 THEN 'Night Orderers (since launch)' ELSE 'Day-Only / No Night Orders' END AS customer_segment,
    COUNT(*) AS customers,
    ROUND(AVG(COALESCE(pr.day_orders_pre, 0)), 2) AS avg_pre_launch_day_orders,
    ROUND(AVG(COALESCE(pr.day_gmv_pre, 0.0)), 2) AS avg_pre_launch_day_gmv,
    ROUND(AVG(COALESCE(f.day_orders_post, 0)), 2) AS avg_post_launch_day_orders,
    ROUND(AVG(COALESCE(f.day_gmv_post, 0.0)), 2) AS avg_post_launch_day_gmv
FROM customers c
LEFT JOIN cust_flags f ON c.customer_id = f.customer_id
LEFT JOIN pre_day pr ON c.customer_id = pr.customer_id
GROUP BY 1
ORDER BY 1 DESC;
