-- Phase 1: 15 business questions answered by hand-written SQL (SQLite dialect).
-- Each block starts with "-- name: <id> | <question>".  scripts/run_analysis.py runs them all.
-- These queries are ALSO reused later as test cases for the AI agent (Phase 4).

-- name: q01_revenue_by_year | What is total revenue and order count per year (excluding cancelled orders)?
SELECT strftime('%Y', o.order_date) AS year,
       COUNT(DISTINCT o.order_id)    AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price), 0) AS revenue_inr
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'cancelled'
GROUP BY year
ORDER BY year;

-- name: q02_monthly_revenue | What is the monthly revenue trend?
SELECT strftime('%Y-%m', o.order_date) AS month,
       ROUND(SUM(oi.quantity * oi.unit_price), 0) AS revenue_inr
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'cancelled'
GROUP BY month
ORDER BY month;

-- name: q03_category_revenue | Which product categories bring the most revenue and profit?
SELECT p.category,
       COUNT(DISTINCT oi.order_id)                              AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price), 0)               AS revenue_inr,
       ROUND(SUM(oi.quantity * (oi.unit_price - p.cost)), 0)    AS gross_profit_inr,
       ROUND(100.0 * SUM(oi.quantity * (oi.unit_price - p.cost))
             / SUM(oi.quantity * oi.unit_price), 1)             AS margin_pct
FROM order_items oi
JOIN products p ON p.product_id = oi.product_id
JOIN orders o   ON o.order_id = oi.order_id
WHERE o.status <> 'cancelled'
GROUP BY p.category
ORDER BY revenue_inr DESC;

-- name: q04_top_products | What are the top 10 products by revenue?
SELECT p.product_name, p.category,
       SUM(oi.quantity) AS units,
       ROUND(SUM(oi.quantity * oi.unit_price), 0) AS revenue_inr
FROM order_items oi
JOIN products p ON p.product_id = oi.product_id
JOIN orders o   ON o.order_id = oi.order_id
WHERE o.status <> 'cancelled'
GROUP BY p.product_id
ORDER BY revenue_inr DESC
LIMIT 10;

-- name: q05_delivery_by_region | How long does delivery take in each region, and how often is it late?
SELECT c.region,
       COUNT(*) AS delivered_orders,
       ROUND(AVG(julianday(o.delivered_date) - julianday(o.order_date)), 1) AS avg_delivery_days,
       ROUND(100.0 * AVG(o.delivered_date > o.estimated_delivery_date), 1)   AS late_pct
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'delivered' AND o.delivered_date IS NOT NULL
GROUP BY c.region
ORDER BY avg_delivery_days DESC;

-- name: q06_late_vs_review | Do late deliveries get worse review scores?
SELECT CASE WHEN o.delivered_date > o.estimated_delivery_date THEN 'late' ELSE 'on time' END AS delivery,
       COUNT(*) AS reviews,
       ROUND(AVG(r.score), 2) AS avg_score,
       ROUND(100.0 * AVG(r.score <= 2), 1) AS pct_1_or_2_stars
FROM reviews r
JOIN orders o ON o.order_id = r.order_id
WHERE o.delivered_date IS NOT NULL
GROUP BY delivery;

-- name: q07_festive_season | How much bigger is the Oct-Nov festive season than an average month?
WITH monthly AS (
    SELECT strftime('%Y-%m', o.order_date) AS month,
           CAST(strftime('%m', o.order_date) AS INTEGER) AS m,
           SUM(oi.quantity * oi.unit_price) AS revenue
    FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status <> 'cancelled'
    GROUP BY month
)
SELECT CASE WHEN m IN (10, 11) THEN 'festive (Oct-Nov)' ELSE 'other months' END AS period,
       ROUND(AVG(revenue), 0) AS avg_monthly_revenue_inr
FROM monthly
GROUP BY period;

-- name: q08_payment_mix | Which payment methods do customers use?
SELECT payment_type,
       COUNT(*) AS payments,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM payments), 1) AS share_pct,
       ROUND(AVG(amount), 0) AS avg_amount_inr
FROM payments
GROUP BY payment_type
ORDER BY payments DESC;

-- name: q09_repeat_by_channel | Which acquisition channel brings the most loyal customers?
WITH per_customer AS (
    SELECT c.customer_id, c.acquisition_channel, COUNT(o.order_id) AS n_orders
    FROM customers c
    LEFT JOIN orders o ON o.customer_id = c.customer_id AND o.status <> 'cancelled'
    GROUP BY c.customer_id
)
SELECT acquisition_channel,
       COUNT(*) AS customers,
       ROUND(AVG(n_orders), 2) AS avg_orders_per_customer,
       ROUND(100.0 * AVG(n_orders >= 2), 1) AS repeat_customer_pct
FROM per_customer
GROUP BY acquisition_channel
ORDER BY avg_orders_per_customer DESC;

-- name: q10_top_cities | Which 10 cities generate the most revenue?
SELECT c.city, c.state,
       COUNT(DISTINCT o.order_id) AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price), 0) AS revenue_inr
FROM orders o
JOIN customers c    ON c.customer_id = o.customer_id
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'cancelled'
GROUP BY c.city, c.state
ORDER BY revenue_inr DESC
LIMIT 10;

-- name: q11_aov_by_channel | What is the average order value on app vs web vs mobile web?
WITH order_totals AS (
    SELECT o.order_id, o.channel, SUM(oi.quantity * oi.unit_price) AS total
    FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status <> 'cancelled'
    GROUP BY o.order_id
)
SELECT channel, COUNT(*) AS orders, ROUND(AVG(total), 0) AS avg_order_value_inr
FROM order_totals
GROUP BY channel
ORDER BY avg_order_value_inr DESC;

-- name: q12_cancel_return_rate | What share of orders are cancelled or returned, by category?
SELECT p.category,
       COUNT(DISTINCT o.order_id) AS orders,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN o.status = 'cancelled' THEN o.order_id END)
             / COUNT(DISTINCT o.order_id), 1) AS cancelled_pct,
       ROUND(100.0 * COUNT(DISTINCT CASE WHEN o.status = 'returned' THEN o.order_id END)
             / COUNT(DISTINCT o.order_id), 1) AS returned_pct
FROM orders o
JOIN order_items oi ON oi.order_id = o.order_id
JOIN products p     ON p.product_id = oi.product_id
GROUP BY p.category
ORDER BY returned_pct DESC;

-- name: q13_top_customers | Who are the top 10 customers by lifetime spend?
SELECT c.customer_id, c.first_name || ' ' || c.last_name AS customer, c.city,
       COUNT(DISTINCT o.order_id) AS orders,
       ROUND(SUM(oi.quantity * oi.unit_price), 0) AS lifetime_spend_inr
FROM customers c
JOIN orders o       ON o.customer_id = c.customer_id
JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'cancelled'
GROUP BY c.customer_id
ORDER BY lifetime_spend_inr DESC
LIMIT 10;

-- name: q14_yoy_growth_by_region | How did revenue grow from 2024 to 2025 in each region?
WITH r AS (
    SELECT c.region, strftime('%Y', o.order_date) AS year,
           SUM(oi.quantity * oi.unit_price) AS revenue
    FROM orders o
    JOIN customers c    ON c.customer_id = o.customer_id
    JOIN order_items oi ON oi.order_id = o.order_id
    WHERE o.status <> 'cancelled'
    GROUP BY c.region, year
)
SELECT region,
       ROUND(SUM(CASE WHEN year = '2024' THEN revenue END), 0) AS revenue_2024,
       ROUND(SUM(CASE WHEN year = '2025' THEN revenue END), 0) AS revenue_2025,
       ROUND(100.0 * (SUM(CASE WHEN year = '2025' THEN revenue END)
                      / SUM(CASE WHEN year = '2024' THEN revenue END) - 1), 1) AS growth_pct
FROM r
GROUP BY region
ORDER BY growth_pct DESC;

-- name: q15_weekday_pattern | Which day of the week gets the most orders?
SELECT CASE strftime('%w', order_date)
         WHEN '0' THEN 'Sun' WHEN '1' THEN 'Mon' WHEN '2' THEN 'Tue' WHEN '3' THEN 'Wed'
         WHEN '4' THEN 'Thu' WHEN '5' THEN 'Fri' ELSE 'Sat' END AS weekday,
       COUNT(*) AS orders
FROM orders
GROUP BY strftime('%w', order_date)
ORDER BY CAST(strftime('%w', order_date) AS INTEGER);
