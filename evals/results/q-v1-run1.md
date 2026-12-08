# Eval: q-v1-run1

Model: `ollama/qwen3-coder:latest (re-graded)` · 2026-12-08

| Metric | Value |
|---|---|
| **Execution accuracy** | **75.0%** (30/40) |
| Easy / Medium / Hard | 100.0% / 86.7% / 46.7% |
| Median latency (p90) | 31.6s (71.8s) |
| Avg tool calls | 2.1 |
| Correct after fixing a SQL error | 0 |
| Avg tokens / question | 6,336 |
| Total cost | $0.0 |

## Failures

### m02 (medium): What is the revenue for each product category?

**Agent answer:** The revenue for each product category is as follows:

- Electronics: ₹8.79 crore
- Home & Kitchen: ₹2.51 crore
- Fashion: ₹2.48 crore
- Sports: ₹1.61 crore
- Beauty: ₹68.33 lakh
- Toys: ₹64.18 lakh
- Books: ₹30.66 lakh
- Grocery: ₹15.38 lakh

Electronics generates the highest revenue at ₹8.79 crore,

Agent SQL:
```sql
SELECT 
    p.category,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
GROUP BY p.category
ORDER BY revenue DESC
```
Gold SQL:
```sql
SELECT p.category, SUM(oi.quantity * oi.unit_price)
FROM order_items oi JOIN products p ON p.product_id = oi.product_id
JOIN orders o ON o.order_id = oi.order_id
WHERE o.status <> 'cancelled' GROUP BY p.category
```

### m03 (medium): What are the top 5 products by revenue?

**Agent answer:** The top 5 products by revenue are:

1. **Max Earbuds** - ₹1.01 crore
2. **Royal Speaker** - ₹95.23 lakh
3. **Ultra Speaker** - ₹66.98 lakh
4. **Ultra Smartwatch** - ₹62.65 lakh
5. **Max Speaker** - ₹61.57 lakh

These five products account for a total revenue of ₹3.87 crore, with Max Earbuds contribu

Agent SQL:
```sql
SELECT 
    p.product_name,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM order_items oi
JOIN products p ON oi.product_id = p.product_id
JOIN orders o ON oi.order_id = o.order_id
WHERE o.status != 'cancelled'
GROUP BY p.product_name
ORDER BY revenue DESC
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

1. Kabir Joshi (C03088) - ₹5.95 lakh
2. Harpreet Mehta (C04751) - ₹4.87 lakh
3. Kavya Singh (C01611) - ₹4.67 lakh
4. Ananya Sharma (C03260) - ₹3.99 lakh
5. Zoya Das (C03903) - ₹3.42 lakh

These customers represent the highest spenders in Beng

Agent SQL:
```sql
SELECT 
    c.customer_id,
    c.first_name,
    c.last_name,
    SUM(oi.quantity * oi.unit_price) AS total_spent
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
WHERE c.city = 'Bengaluru'
GROUP BY c.customer_id, c.first_name, c.last_name
ORDER BY total_spent DESC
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

### h02 (hard): What percentage of delivered orders in Assam arrived late?

**Agent answer:** In Assam, 38.07% of delivered orders arrived late. This means that out of 373 delivered orders in the state, 142 (or about 38%) were delivered after their estimated delivery date. This represents a significant portion of orders that didn't meet their expected delivery timelines, which could impact c

Agent SQL:
```sql
SELECT 
    COUNT(*) as total_delivered_orders,
    SUM(CASE WHEN o.delivered_date > o.estimated_delivery_date THEN 1 ELSE 0 END) as late_deliveries,
    ROUND(
        (SUM(CASE WHEN o.delivered_date > o.estimated_delivery_date THEN 1 ELSE 0 END) * 100.0 / COUNT(*)), 
        2
    ) as percentage_late
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
WHERE c.state = 'Assam' 
AND o.status = 'delivered'
```
Gold SQL:
```sql
SELECT 100.0 * AVG(o.delivered_date > o.estimated_delivery_date)
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE c.state = 'Assam' AND o.status = 'delivered' AND o.delivered_date IS NOT NULL
```

### h04 (hard): What is the average delivery time in days for each region, for orders with status delivered?

**Agent answer:** The average delivery times by region are as follows:

- South region: 4.56 days (fastest)
- West region: 4.77 days
- North region: 5.36 days
- East region: 6.82 days
- North-East region: 12.01 days (slowest)

The South region has the fastest average delivery time at just over 4 days, while the North

Agent SQL:
```sql
SELECT 
    c.region,
    AVG(JULIANDAY(o.delivered_date) - JULIANDAY(o.order_date)) AS avg_delivery_days
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.delivered_date IS NOT NULL
GROUP BY c.region
ORDER BY avg_delivery_days
```
Gold SQL:
```sql
SELECT c.region, AVG(julianday(o.delivered_date) - julianday(o.order_date))
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'delivered' AND o.delivered_date IS NOT NULL GROUP BY c.region
```

### h05 (hard): What is the revenue growth percentage from 2024 to 2025?

**Agent answer:** Based on the data, I can now calculate the revenue growth percentage from 2024 to 2025.

The revenue in 2024 was ₹7.31 crore and in 2025 it was ₹9.07 crore.

Using the formula: ((2025 Revenue - 2024 Revenue) / 2024 Revenue) * 100

Growth percentage = ((9.07 - 7.31) / 7.31) * 100 = 24.07%

The revenu

Agent SQL:
```sql
SELECT 
    strftime('%Y', o.order_date) as year,
    SUM(oi.quantity * oi.unit_price) as revenue
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
WHERE o.status != 'cancelled'
GROUP BY strftime('%Y', o.order_date)
ORDER BY year
```
Gold SQL:
```sql
WITH y AS (
  SELECT strftime('%Y', o.order_date) AS yr, SUM(oi.quantity * oi.unit_price) AS rev
  FROM orders o JOIN order_items oi ON oi.order_id = o.order_id
  WHERE o.status <> 'cancelled' GROUP BY yr)
SELECT 100.0 * ((SELECT rev FROM y WHERE yr = '2025') / (SELECT rev FROM y WHERE yr = '2024') - 1)
```

### h06 (hard): For each acquisition channel, what is the average number of non-cancelled orders per customer?

**Agent answer:** Based on the query results, I can provide the average number of non-cancelled orders per customer for each acquisition channel:

The referral channel has the highest average with 9.83 orders per customer, followed by email at 5.26 orders per customer, organic at 5.18 orders per customer, social at 4

Agent SQL:
```sql
SELECT 
    c.acquisition_channel,
    COUNT(DISTINCT c.customer_id) as total_customers,
    COUNT(o.order_id) as total_orders,
    CAST(COUNT(o.order_id) AS FLOAT) / COUNT(DISTINCT c.customer_id) as avg_orders_per_customer
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
WHERE o.status != 'cancelled'
GROUP BY c.acquisition_channel
ORDER BY avg_orders_per_customer DESC
```
Gold SQL:
```sql
WITH pc AS (
  SELECT c.customer_id, c.acquisition_channel, COUNT(o.order_id) AS n
  FROM customers c LEFT JOIN orders o ON o.customer_id = c.customer_id AND o.status <> 'cancelled'
  GROUP BY c.customer_id)
SELECT acquisition_channel, AVG(n) FROM pc GROUP BY acquisition_channel
```

### h08 (hard): Which state has the highest percentage of late deliveries?

**Agent answer:** Based on the data analysis, Meghalaya has the highest percentage of late deliveries at 39.57%. This means that nearly 40% of orders delivered to customers in Meghalaya were delivered after the estimated delivery date.

This is followed by Jammu and Kashmir (39.27%) and Manipur (39.23%). The high per

Agent SQL:
```sql
SELECT 
    c.state,
    COUNT(*) as total_orders,
    SUM(CASE WHEN o.delivered_date > o.estimated_delivery_date THEN 1 ELSE 0 END) as late_deliveries,
    ROUND((SUM(CASE WHEN o.delivered_date > o.estimated_delivery_date THEN 1 ELSE 0 END) * 100.0 / COUNT(*)), 2) as late_percentage
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.delivered_date IS NOT NULL 
    AND o.estimated_delivery_date IS NOT NULL
GROUP BY c.state
ORDER BY late_percentage DESC
LIMIT 10
```
Gold SQL:
```sql
SELECT c.state, 100.0 * AVG(o.delivered_date > o.estimated_delivery_date) AS late_pct
FROM orders o JOIN customers c ON c.customer_id = o.customer_id
WHERE o.status = 'delivered' AND o.delivered_date IS NOT NULL
GROUP BY c.state ORDER BY late_pct DESC LIMIT 1
```

### h12 (hard): How many customers who signed up in 2024 never placed an order?

**Agent answer:** Among the 2,606 customers who signed up in 2024, 296 customers (11.4%) never placed an order. This means that 2,310 customers (88.6%) made at least one purchase during the period covered by the database.

The pie chart shows the distribution of these customers: while the majority (88.6%) did place o

Agent SQL:
```sql
WITH customer_analysis AS (
    SELECT 
        COUNT(*) as total_customers_2024
    FROM customers 
    WHERE strftime('%Y', signup_date) = '2024'
),
orders_placed AS (
    SELECT 
        COUNT(DISTINCT c.customer_id) as customers_with_orders
    FROM customers c
    INNER JOIN orders o ON c.customer_id = o.customer_id
    WHERE strftime('%Y', c.signup_date) = '2024'
)
SELECT 
    'Customers with Orders' as status,
    customers_with_orders as count
FROM orders_placed
UNION ALL
SELECT 
    'Customers without Orders' as status,
    total_customers_2024 - customers_with_orders as count
FROM customer_analysis, orders_placed
```
Gold SQL:
```sql
SELECT COUNT(*) FROM customers c
WHERE strftime('%Y', c.signup_date) = '2024'
  AND NOT EXISTS (SELECT 1 FROM orders o WHERE o.customer_id = c.customer_id)
```

### h15 (hard): Compare average monthly revenue in the festive months (October and November) with all other months.

**Agent answer:** I couldn't finish this one. Try rephrasing or narrowing the question.

Agent SQL:
```sql
WITH monthly_revenue AS (
    SELECT 
        strftime('%Y-%m', order_date) as month,
        SUM(oi.quantity * oi.unit_price) as revenue
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.status != 'cancelled'
    GROUP BY strftime('%Y-%m', order_date)
)
SELECT 
    (SELECT AVG(revenue) FROM monthly_revenue WHERE CAST(strftime('%m', month) AS INTEGER) IN (10, 11)) as avg_festive_revenue,
    (SELECT AVG(revenue) FROM monthly_revenue WHERE CAST(strftime('%m', month) AS INTEGER) NOT IN (10, 11)) as avg_non_festive_revenue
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
