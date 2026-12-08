# Eval: g-v1-run2

Model: `ollama/gemma4:e4b · prompt v1 (re-graded)` · 2026-12-08

| Metric | Value |
|---|---|
| **Execution accuracy** | **90.0%** (36/40) |
| Easy / Medium / Hard | 100.0% / 93.3% / 80.0% |
| Median latency (p90) | 11.3s (22.8s) |
| Avg tool calls | 1.62 |
| Correct after fixing a SQL error | 1 |
| Avg tokens / question | 4,859 |
| Total cost | $0.0 |

## Failures

### m03 (medium): What are the top 5 products by revenue?

**Agent answer:** The top 5 products by revenue are led by **Max Earbuds**, which generated ₹1.01 crore. The combined revenue from these top five products is ₹3.87 crore.

Here is the breakdown of the top performers:

1.  **Max Earbuds:** ₹1.01 crore
2.  **Royal Speaker:** ₹95.23 lakh
3.  **Ultra Speaker:** ₹66.98 la

Agent SQL:
```sql
SELECT
  T2.product_name,
  SUM(T1.quantity * T1.unit_price) AS total_revenue
FROM order_items AS T1
INNER JOIN products AS T2
  ON T1.product_id = T2.product_id
INNER JOIN orders AS T3
  ON T1.order_id = T3.order_id
WHERE
  T3.status != 'cancelled'
GROUP BY
  T2.product_name
ORDER BY
  total_revenue DESC
LIMIT 5
```
Gold SQL:
```sql
SELECT p.product_name, SUM(oi.quantity * oi.unit_price) AS revenue
FROM order_items oi JOIN products p ON p.product_id = oi.product_id
JOIN orders o ON o.order_id = oi.order_id
WHERE o.status <> 'cancelled' GROUP BY p.product_id ORDER BY revenue DESC LIMIT 5
```

### h02 (hard): What percentage of delivered orders in Assam arrived late?

**Agent answer:** Based on the data, **38.07%** of delivered orders in Assam arrived late.

This calculation includes all orders marked as 'delivered' where the actual delivery date was past the estimated delivery date.

Agent SQL:
```sql
SELECT
    CAST(SUM(CASE WHEN T1.delivered_date > T1.estimated_delivery_date THEN 1 ELSE 0 END) AS REAL) * 100.0 / COUNT(T1.order_id) AS percentage_late
FROM orders AS T1
INNER JOIN customers AS T2
  ON T1.customer_id = T2.customer_id
WHERE
  T2.state = 'Assam' AND T1.status = 'delivered'
```
Gold SQL:
```sql
SELECT 100.0 * AVG(o.delivered_date > o.estimated_delivery_date)
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE c.state = 'Assam' AND o.status = 'delivered' AND o.delivered_date IS NOT NULL
```

### h04 (hard): What is the average delivery time in days for each region, for orders with status delivered?

**Agent answer:** The average delivery time for delivered orders varies across regions, with the **North-East** region showing the longest average delivery time at **0.33 days**. Conversely, the **South** region recorded the shortest average delivery time at **-0.66 days**.

Overall, most regions show an average deli

Agent SQL:
```sql
SELECT
  T2.region,
  AVG(JULIANDAY(T1.delivered_date) - JULIANDAY(T1.estimated_delivery_date)) AS average_delivery_time_days
FROM orders AS T1
INNER JOIN customers AS T2
  ON T1.customer_id = T2.customer_id
WHERE
  T1.status = 'delivered' AND T1.delivered_date IS NOT NULL
GROUP BY
  T2.region
```
Gold SQL:
```sql
SELECT c.region, AVG(julianday(o.delivered_date) - julianday(o.order_date))
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'delivered' AND o.delivered_date IS NOT NULL GROUP BY c.region
```

### h06 (hard): For each acquisition channel, what is the average number of non-cancelled orders per customer?

**Agent answer:** The average number of non-cancelled orders per customer varies significantly by acquisition channel. The **referral** channel leads with the highest average of 9.83 orders per customer, indicating strong customer loyalty or high-value referrals. Conversely, **paid_ads** has the lowest average at 4.1

Agent SQL:
```sql
WITH CustomerOrderCounts AS (
    SELECT
        customer_id,
        COUNT(order_id) AS non_cancelled_order_count
    FROM orders
    WHERE status != 'cancelled'
    GROUP BY customer_id
)
SELECT
    c.acquisition_channel,
    CAST(AVG(coc.non_cancelled_order_count) AS REAL) AS average_orders_per_customer
FROM customers c
JOIN CustomerOrderCounts coc ON c.customer_id = coc.customer_id
GROUP BY c.acquisition_channel
```
Gold SQL:
```sql
WITH pc AS (
  SELECT c.customer_id, c.acquisition_channel, COUNT(o.order_id) AS n
  FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id AND o.status <> 'cancelled'
  GROUP BY c.customer_id)
SELECT acquisition_channel, AVG(n) FROM pc GROUP BY acquisition_channel
```
