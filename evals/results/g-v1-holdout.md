# Eval: g-v1-holdout

Model: `ollama/gemma4:e4b · prompt v1 (re-graded)` · 2026-12-08

| Metric | Value |
|---|---|
| **Execution accuracy** | **80.0%** (8/10) |
| Easy / Medium / Hard | 100.0% / 100.0% / 66.7% |
| Median latency (p90) | 14.7s (30.7s) |
| Avg tool calls | 1.7 |
| Correct after fixing a SQL error | 0 |
| Avg tokens / question | 5,312 |
| Total cost | $0.0 |

## Failures

### x06 (hard): For each customer segment, what is the average lifetime spend per customer (including customers who never ordered)?

**Agent answer:** The average lifetime spend varies slightly across segments, with **Small Business** customers having the highest average spend at ₹35,829. The **Consumer** segment follows closely at ₹34,122, while the **Corporate** segment has the lowest average spend at ₹34,070.

This analysis includes all custome

Agent SQL:
```sql
WITH CustomerSpend AS (
    SELECT
        o.customer_id,
        SUM(oi.quantity * oi.unit_price) AS total_spend
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    GROUP BY o.customer_id
)
SELECT
    c.segment,
    AVG(COALESCE(cs.total_spend, 0)) AS average_lifetime_spend
FROM customers c
LEFT JOIN CustomerSpend cs ON c.customer_id = cs.customer_id
GROUP BY c.segment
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

**Agent answer:** Manipur recorded the highest revenue growth percentage from 2024 to 2025, achieving a growth of 67.29%. The revenue increased from ₹5.67 lakh in 2024 to ₹9.49 lakh in 2025.

Agent SQL:
```sql
WITH Revenue2024 AS (
    SELECT
        c.state,
        SUM(oi.quantity * oi.unit_price) AS revenue_2024
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE
        strftime('%Y', o.order_date) = '2024' AND o.status != 'cancelled'
    GROUP BY
        c.state
),
Revenue2025 AS (
    SELECT
        c.state,
        SUM(oi.quantity * oi.unit_price) AS revenue_2025
    FROM customers c
    JOIN orders o ON c.customer_id = o.customer_id
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE
        strftime('%Y', o.order_date) = '2025' AND o.status != 'cancelled'
    GROUP BY
        c.state
)
SELECT
    COALESCE(r24.state, r25.state) AS state,
    r24.revenue_2024,
    r25.revenue_2025,
    CASE
        WHEN r24.revenue_2024 = 0 THEN
            CASE WHEN r25.revenue_2025 > 0 THEN 100.00 ELSE 0.00 END -- Infinite growth if 0 to >0
        WHEN r24.revenue_2024 > 0 THEN
            ((r25.revenue_2025 - r24.revenue_2024) * 1.0 / r24.revenue_2024) * 100
        ELSE 0.00
    END AS growth_percentage
FROM Revenue2024 r24
FULL JOIN Revenue2025 r25 ON r24.state = r25.state
WHERE
    r24.revenue_2024 IS NOT NULL OR r25.revenue_2025 IS NOT NULL
ORDER BY
    growth_percentage DESC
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
