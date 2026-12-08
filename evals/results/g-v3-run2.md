# Eval: g-v3-run2

Model: `ollama/gemma4:e4b · prompt v3 (re-graded)` · 2026-12-08

| Metric | Value |
|---|---|
| **Execution accuracy** | **82.5%** (33/40) |
| Easy / Medium / Hard | 100.0% / 93.3% / 60.0% |
| Median latency (p90) | 11.6s (24.8s) |
| Avg tool calls | 1.55 |
| Correct after fixing a SQL error | 1 |
| Avg tokens / question | 5,108 |
| Total cost | $0.0 |

## Failures

### m03 (medium): What are the top 5 products by revenue?

**Agent answer:** The top 5 products by revenue are:

1.  **Max Earbuds:** ₹1.05 crore
2.  **Royal Speaker:** ₹98.18 lakh
3.  **Ultra Smartwatch:** ₹66.59 lakh
4.  **Max Speaker:** ₹64.03 lakh
5.  **Urban Phone:** ₹61.81 lakh

Collectively, these top 5 products generated a total revenue of ₹3.96 crore. The Max Earbud

Agent SQL:
```sql
SELECT
  T2.product_name,
  SUM(T1.quantity * T1.unit_price) AS total_revenue
FROM order_items AS T1
INNER JOIN products AS T2
  ON T1.product_id = T2.product_id
GROUP BY
  T2.product_id,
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

### h01 (hard): Which customers in Bangalore spent the most? Show the top 5.

**Agent answer:** The top 5 customers in Bengaluru who spent the most are:

1.  **Kabir Joshi:** ₹5.95 lakh
2.  **Harpreet Mehta:** ₹4.87 lakh
3.  **Kavya Singh:** ₹4.67 lakh
4.  **Ananya Sharma:** ₹3.99 lakh
5.  **Zoya Das:** ₹3.42 lakh

These five customers collectively spent ₹22.91 lakh.

Agent SQL:
```sql
SELECT
  T1.first_name,
  T1.last_name,
  SUM(T3.quantity * T3.unit_price) AS total_spent
FROM customers AS T1
INNER JOIN orders AS T2
  ON T1.customer_id = T2.customer_id
INNER JOIN order_items AS T3
  ON T2.order_id = T3.order_id
WHERE
  T1.city = 'Bengaluru'
GROUP BY
  T1.customer_id,
  T1.first_name,
  T1.last_name
ORDER BY
  total_spent DESC
LIMIT 5
```
Gold SQL:
```sql
SELECT SUM(oi.quantity * oi.unit_price) AS spend
FROM customers c JOIN orders o ON o.customer_id = c.customer_id
JOIN order_items oi ON oi.order_id = o.order_id
WHERE c.city = 'Bengaluru' AND o.status <> 'cancelled'
GROUP BY c.customer_id ORDER BY spend DESC LIMIT 5
```

### h04 (hard): What is the average delivery time in days for each region, for orders with status delivered?

**Agent answer:** The average delivery time for delivered orders varies significantly by region.

The **North-East** region has the longest average delivery time at **0.33 days**, suggesting deliveries are slightly late on average.

In contrast, all other regions—East (-0.5 days), North (-0.58 days), South (-0.66 day

Agent SQL:
```sql
SELECT
  T2.region,
  AVG(julianday(T1.delivered_date) - julianday(T1.estimated_delivery_date)) AS average_delivery_days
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

### h08 (hard): Which state has the highest percentage of late deliveries?

**Agent answer:** Meghalaya has the highest percentage of late deliveries, with 39.57% of delivered orders arriving after the estimated date. This suggests that delivery logistics in this state may require immediate review to improve customer satisfaction.

Agent SQL:
```sql
SELECT
  T2.state,
  CAST(SUM(CASE WHEN T1.delivered_date > T1.estimated_delivery_date THEN 1 ELSE 0 END) AS REAL) AS late_deliveries,
  COUNT(T1.order_id) AS total_delivered_orders,
  CAST(SUM(CASE WHEN T1.delivered_date > T1.estimated_delivery_date THEN 1 ELSE 0 END) AS REAL) * 100.0 / COUNT(T1.order_id) AS late_percentage
FROM orders AS T1
INNER JOIN customers AS T2
  ON T1.customer_id = T2.customer_id
WHERE
  T1.delivered_date IS NOT NULL
GROUP BY
  T2.state
ORDER BY
  late_percentage DESC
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
SELECT
  strftime('%Y-%m', T1.order_date) AS sales_month,
  SUM(T2.quantity * T2.unit_price) AS total_revenue
FROM orders AS T1
INNER JOIN order_items AS T2
  ON T1.order_id = T2.order_id
WHERE
  strftime('%Y', T1.order_date) = '2025'
GROUP BY
  sales_month
ORDER BY
  total_revenue DESC
LIMIT 1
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

Agent SQL:
```sql
SELECT SUM(T1.quantity * T1.unit_price) AS total_revenue
FROM order_items AS T1
INNER JOIN orders AS T2 ON T1.order_id = T2.order_id
INNER JOIN customers AS T3 ON T2.customer_id = T3.customer_id
WHERE T3.city = 'Gurugram' AND strftime('%Y', T2.order_date) = '2025'
```
Gold SQL:
```sql
SELECT SUM(oi.quantity * oi.unit_price)
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
JOIN order_items oi ON oi.order_id = o.order_id
WHERE c.city = 'Gurugram' AND o.status <> 'cancelled' AND strftime('%Y', o.order_date) = '2025'
```

### h15 (hard): Compare average monthly revenue in the festive months (October and November) with all other months.

**Agent answer:** Based on the available data, the average monthly revenue for all months outside of October and November is ₹68.22 lakh.

The comparison for the festive months (October and November) could not be completed as no data was returned for that period. Therefore, we can only report the average revenue for 

Agent SQL:
```sql
WITH MonthlyRevenue AS (
    SELECT
        strftime('%Y-%m', T1.order_date) AS sales_month,
        SUM(T2.quantity * T2.unit_price) AS monthly_revenue
    FROM orders AS T1
    JOIN order_items AS T2 ON T1.order_id = T2.order_id
    WHERE T1.status != 'cancelled'
    GROUP BY sales_month
)
SELECT
    CASE
        WHEN strftime('%m', sales_month) IN ('10', '11') THEN 'Festive Months (Oct/Nov)'
        ELSE 'Other Months'
    END AS month_group,
    AVG(monthly_revenue) AS average_monthly_revenue
FROM MonthlyRevenue
GROUP BY month_group
```
Gold SQL:
```sql
WITH m AS (
  SELECT strftime('%Y-%m', o.order_date) AS month, CAST(strftime('%m', o.order_date) AS INTEGER) AS mm,
         SUM(oi.quantity * oi.unit_price) AS rev
  FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'cancelled' GROUP BY month)
SELECT AVG(rev) FROM m GROUP BY mm IN (10, 11)
```
