# Eval: g-v2-run1

Model: `ollama/gemma4:e4b · prompt v2 (re-graded)` · 2026-12-08

| Metric | Value |
|---|---|
| **Execution accuracy** | **87.5%** (35/40) |
| Easy / Medium / Hard | 100.0% / 100.0% / 66.7% |
| Median latency (p90) | 10.6s (19.9s) |
| Avg tool calls | 1.65 |
| Correct after fixing a SQL error | 2 |
| Avg tokens / question | 5,187 |
| Total cost | $0.0 |

## Failures

### h04 (hard): What is the average delivery time in days for each region, for orders with status delivered?

**Agent answer:** The average delivery time for delivered orders varies across regions, with the **South** region showing the fastest average delivery time at **-0.66 days**, suggesting deliveries are, on average, arriving before the estimated date.

The **North-East** region has the longest average delivery time at 

Agent SQL:
```sql
SELECT
  T1.region,
  AVG(JULIANDAY(T2.delivered_date) - JULIANDAY(T2.estimated_delivery_date)) AS average_delivery_days
FROM customers AS T1
INNER JOIN orders AS T2
  ON T1.customer_id = T2.customer_id
WHERE
  T2.status = 'delivered' AND T2.delivered_date IS NOT NULL
GROUP BY
  T1.region
```
Gold SQL:
```sql
SELECT c.region, AVG(julianday(o.delivered_date) - julianday(o.order_date))
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'delivered' AND o.delivered_date IS NOT NULL GROUP BY c.region
```

### h05 (hard): What is the revenue growth percentage from 2024 to 2025?

**Agent answer:** The revenue grew by **24.0%** from 2024 to 2025.

The total revenue in 2024 was ₹7.31 crore, which increased to ₹9.07 crore in 2025. This indicates a strong year-over-year growth in sales.

Agent SQL:
```sql
SELECT
  strftime('%Y', T1.order_date) AS order_year,
  SUM(T2.quantity * T2.unit_price) AS total_revenue
FROM orders AS T1
INNER JOIN order_items AS T2
  ON T1.order_id = T2.order_id
WHERE
  T1.status != 'cancelled' AND strftime('%Y', T1.order_date) IN ('2024', '2025')
GROUP BY
  order_year
ORDER BY
  order_year
```
Gold SQL:
```sql
WITH y AS (
  SELECT strftime('%Y', o.order_date) AS yr, SUM(oi.quantity * oi.unit_price) AS rev
  FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'cancelled' GROUP BY yr)
SELECT 100.0 * ((SELECT rev FROM y WHERE yr = '2025') / (SELECT rev FROM y WHERE yr = '2024') - 1)
```

### h08 (hard): Which state has the highest percentage of late deliveries?

**Agent answer:** Meghalaya has the highest percentage of late deliveries, with 39.57% of orders being delivered after the estimated date. This suggests that delivery logistics in this state may require review to improve customer satisfaction.

Agent SQL:
```sql
SELECT
    T1.state,
    CAST(SUM(CASE WHEN T2.delivered_date > T2.estimated_delivery_date THEN 1 ELSE 0 END) AS REAL) * 100.0 / COUNT(T2.order_id) AS late_delivery_percentage
FROM
    customers AS T1
INNER JOIN
    orders AS T2 ON T1.customer_id = T2.customer_id
WHERE
    T2.delivered_date IS NOT NULL
GROUP BY
    T1.state
ORDER BY
    late_delivery_percentage DESC
LIMIT 1
```
Gold SQL:
```sql
SELECT c.state, 100.0 * AVG(o.delivered_date > o.estimated_delivery_date) AS late_pct
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'delivered' AND o.delivered_date IS NOT NULL
GROUP BY c.state ORDER BY late_pct DESC LIMIT 1
```

### h11 (hard): Which month of 2025 had the highest revenue, and how much was it?

**Agent answer:** The month of November 2025 had the highest revenue, totaling ₹1.42 crore.

Agent SQL:
```sql
SELECT strftime('%Y-%m', T1.order_date) AS sales_month, SUM(T2.quantity * T2.unit_price) AS total_revenue FROM orders AS T1 JOIN order_items AS T2 ON T1.order_id = T2.order_id WHERE strftime('%Y', T1.order_date) = '2025' GROUP BY sales_month ORDER BY total_revenue DESC LIMIT 1
```
Gold SQL:
```sql
SELECT strftime('%Y-%m', o.order_date) AS month, SUM(oi.quantity * oi.unit_price) AS rev
FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
WHERE o.status <> 'cancelled' AND strftime('%Y', o.order_date) = '2025'
GROUP BY month ORDER BY rev DESC LIMIT 1
```

### h14 (hard): How much revenue came from customers in Gurgaon in 2025?

**Agent answer:** The total revenue generated from customers in Gurugram (formerly Gurgaon) in 2025 was ₹58.90 lakh.

This calculation includes all items from orders placed by customers residing in Gurugram during the year 2025.

Agent SQL:
```sql
SELECT SUM(oi.quantity * oi.unit_price) AS total_revenue
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
WHERE c.city = 'Gurugram' AND strftime('%Y', o.order_date) = '2025'
```
Gold SQL:
```sql
SELECT SUM(oi.quantity * oi.unit_price)
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
JOIN order_items oi ON oi.order_id = o.order_id
WHERE c.city = 'Gurugram' AND o.status <> 'cancelled' AND strftime('%Y', o.order_date) = '2025'
```
