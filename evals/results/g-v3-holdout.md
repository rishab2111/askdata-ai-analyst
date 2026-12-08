# Eval: g-v3-holdout

Model: `ollama/gemma4:e4b · prompt v3 (re-graded)` · 2026-12-08

| Metric | Value |
|---|---|
| **Execution accuracy** | **70.0%** (7/10) |
| Easy / Medium / Hard | 100.0% / 66.7% / 66.7% |
| Median latency (p90) | 14.7s (32.3s) |
| Avg tool calls | 1.7 |
| Correct after fixing a SQL error | 0 |
| Avg tokens / question | 5,922 |
| Total cost | $0.0 |

## Failures

### x02 (medium): What is the total revenue from the Beauty category in 2024?

**Agent answer:** The total revenue generated from the Beauty category in 2024 was ₹29.91 lakh. This figure represents the combined sales of all beauty products across all orders placed in that year.

Agent SQL:
```sql
SELECT SUM(T1.quantity * T1.unit_price) AS total_revenue
FROM order_items AS T1
INNER JOIN orders AS T2
  ON T1.order_id = T2.order_id
INNER JOIN products AS T3
  ON T1.product_id = T3.product_id
WHERE
  T3.category = 'Beauty' AND STRFTIME('%Y', T2.order_date) = '2024'
```
Gold SQL:
```sql
SELECT SUM(oi.quantity * oi.unit_price)
FROM order_items oi JOIN products p ON p.product_id = oi.product_id
JOIN orders o ON o.order_id = oi.order_id
WHERE p.category = 'Beauty' AND o.status <> 'cancelled' AND strftime('%Y', o.order_date) = '2024'
```

### x06 (hard): For each customer segment, what is the average lifetime spend per customer (including customers who never ordered)?

**Agent answer:** The average lifetime spend varies across the customer segments.

The **Small Business** segment has the highest average lifetime spend at ₹35,829. The Consumer segment follows closely at ₹34,122, while the Corporate segment has the lowest average spend at ₹34,070.

This analysis includes all custome

Agent SQL:
```sql
WITH CustomerTotalSpend AS (
    -- Calculate total spend for every customer who has placed an order
    SELECT
        O.customer_id,
        SUM(OI.quantity * OI.unit_price) AS total_spend
    FROM orders AS O
    JOIN order_items AS OI ON O.order_id = OI.order_id
    GROUP BY O.customer_id
)
SELECT
    T1.segment,
    AVG(COALESCE(T2.total_spend, 0)) AS average_lifetime_spend
FROM customers AS T1
LEFT JOIN CustomerTotalSpend AS T2 ON T1.customer_id = T2.customer_id
GROUP BY T1.segment
```
Gold SQL:
```sql
WITH s AS (
  SELECT c.customer_id, c.segment,
         COALESCE(SUM(CASE WHEN o.status <> 'cancelled' THEN oi.quantity * oi.unit_price END), 0) AS spend
  FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id
  LEFT JOIN order_items oi ON oi.order_id = o.order_id
  GROUP BY c.customer_id)
SELECT segment, AVG(spend) FROM s GROUP BY segment
```

### x09 (hard): Which state had the highest revenue growth percentage from 2024 to 2025?

**Agent answer:** Tamil Nadu had the highest revenue growth percentage from 2024 to 2025, achieving a growth of 67.04%. This was driven by a significant increase in revenue, moving from ₹41.98 lakh in 2024 to ₹70.12 lakh in 2025.

Agent SQL:
```sql
WITH Revenue2024 AS (
    SELECT
        c.state,
        SUM(oi.quantity * oi.unit_price) AS revenue_2024
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE STRFTIME('%Y', o.order_date) = '2024'
    GROUP BY c.state
),
Revenue2025 AS (
    SELECT
        c.state,
        SUM(oi.quantity * oi.unit_price) AS revenue_2025
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE STRFTIME('%Y', o.order_date) = '2025'
    GROUP BY c.state
)
SELECT
    COALESCE(r24.state, r25.state) AS state,
    r24.revenue_2024,
    r25.revenue_2025,
    CASE
        -- Case 1: 2024 revenue is 0 or NULL
        WHEN r24.revenue_2024 IS NULL OR r24.revenue_2024 = 0 THEN
            CASE WHEN r25.revenue_2025 > 0 THEN 999999.0 ELSE 0.0 END -- Assign a very high number for infinite growth
        -- Case 2: Normal calculation
        WHEN r24.revenue_2024 > 0 THEN
            ((r25.revenue_2025 - r24.revenue_2024) * 100.0) / r24.revenue_2024
        -- Case 3: Both are 0/NULL (shouldn't happen if we join correctly, but safe to include)
        ELSE 0.0
    END AS growth_percentage
FROM Revenue2024 r24
LEFT JOIN Revenue2025 r25 ON r24.state = r25.state
UNION ALL
SELECT
    r25.state,
    NULL,
    r25.revenue_2025,
    CASE
        WHEN r24.revenue_2024 IS NULL OR r24.revenue_2024 = 0 THEN
            CASE WHEN r25.revenue_2025 > 0 THEN 999999.0 ELSE 0.0 END
        WHEN r24.revenue_2024 > 0 THEN
            ((r25.revenue_2025 - r24.revenue_2024) * 100.0) / r24.revenue_2024
        ELSE 0.0
    END
FROM Revenue2025 r25
LEFT JOIN Revenue2024 r24 ON r25.state = r24.state
WHERE r24.state IS NULL AND r25.state IS NOT NULL
```
Gold SQL:
```sql
WITH r AS (
  SELECT c.state,
         SUM(CASE WHEN strftime('%Y', o.order_date) = '2024' THEN oi.quantity * oi.unit_price END) AS y24,
         SUM(CASE WHEN strftime('%Y', o.order_date) = '2025' THEN oi.quantity * oi.unit_price END) AS y25
  FROM orders o JOIN customers c ON c.customer_id = o.customer_id
  JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'cancelled' GROUP BY c.state)
SELECT state, 100.0 * (y25 / y24 - 1) AS g FROM r ORDER BY g DESC LIMIT 1
```
