# Phase 2 - single-shot text-to-SQL samples

Model: `ollama/qwen3-coder:latest`. One LLM call per question, no retries.

**6/8 queries ran and returned rows.** "Ran" is not the same as "correct": Phase 4 measures correctness.

## What is total revenue per year?

**Status:** ✅ ran  ·  3.3s

```sql
SELECT 
    strftime('%Y', o.order_date) AS year,
    SUM(oi.quantity * oi.unit_price) AS total_revenue
FROM orders o
JOIN order_items oi ON o.order_id = oi.order_id
WHERE o.status != 'cancelled'
GROUP BY strftime('%Y', o.order_date)
ORDER BY year
```

|   year |   total_revenue |
|-------:|----------------:|
|   2024 |     7.30764e+07 |
|   2025 |     9.06607e+07 |

## Which product category has the highest revenue?

**Status:** ✅ ran  ·  8.9s

```sql
SELECT 
    p.category
FROM order_items oi
JOIN orders o ON oi.order_id = o.order_id
JOIN products p ON oi.product_id = p.product_id
WHERE o.status != 'cancelled'
GROUP BY p.category
ORDER BY SUM(oi.quantity * oi.unit_price) DESC
LIMIT 1
```

| category    |
|:------------|
| Electronics |

## How many customers do we have in each region?

**Status:** ✅ ran  ·  5.9s

```sql
SELECT region, COUNT(*) as customer_count
FROM customers
GROUP BY region
```

| region     |   customer_count |
|:-----------|-----------------:|
| East       |              518 |
| North      |             1513 |
| North-East |              179 |
| South      |             1360 |
| West       |             1430 |

## What is the average review score for each payment type?

**Status:** ✅ ran  ·  8.7s

```sql
SELECT 
    p.payment_type,
    AVG(r.score) AS average_review_score
FROM payments p
JOIN orders o ON p.order_id = o.order_id
JOIN reviews r ON o.order_id = r.order_id
WHERE o.status != 'cancelled'
GROUP BY p.payment_type
ORDER BY average_review_score DESC
```

| payment_type     |   average_review_score |
|:-----------------|-----------------------:|
| Credit Card      |                4.00522 |
| UPI              |                3.9918  |
| Wallet           |                3.96923 |
| Cash on Delivery |                3.96158 |
| Debit Card       |                3.96064 |
| Net Banking      |                3.95378 |

## Which 5 cities have the slowest average delivery time in days?

**Status:** ✅ ran  ·  9.4s

```sql
SELECT 
    c.city,
    AVG(JULIANDAY(o.delivered_date) - JULIANDAY(o.order_date)) AS avg_delivery_days
FROM orders o
JOIN customers c ON o.customer_id = c.customer_id
WHERE o.status = 'delivered' AND o.delivered_date IS NOT NULL
GROUP BY c.city
ORDER BY avg_delivery_days DESC
LIMIT 5
```

| city     |   avg_delivery_days |
|:---------|--------------------:|
| Imphal   |            13.5     |
| Shillong |            12.1838  |
| Guwahati |            11.3135  |
| Srinagar |            11.1651  |
| Patna    |             8.84604 |

## What percentage of orders in Assam were delivered late?

**Status:** ❌ near "to": syntax error  ·  9.0s

```sql
WITH assam_orders AS (
    SELECT o.order_id, o.delivered_date, o.estimated_delivery_date
    FROM orders o
    JOIN customers c ON o.customer_id = c.customer_id
    WHERE c.state = 'Assam'
),
late_deliveries AS (
    SELECT COUNT(*) as late_count
    FROM assam_orders
    WHERE delivered_date > estimated_delivery_date
),
total_orders AS (
    SELECT COUNT(*) as total_count
    FROM assam_orders
)
SELECT ROUND((ld.late_count * 100.0 / to.total_count), 2) as percentage_late
FROM late_deliveries ld, total_orders to
```

## Which customers in Bangalore spent the most?

**Status:** ⚠️ empty result  ·  8.7s

```sql
SELECT 
    c.customer_id,
    c.first_name,
    c.last_name,
    SUM(oi.quantity * oi.unit_price) AS total_spent
FROM customers c
JOIN orders o ON c.customer_id = o.customer_id
JOIN order_items oi ON o.order_id = oi.order_id
WHERE c.city = 'Bangalore'
  AND o.status != 'cancelled'
GROUP BY c.customer_id, c.first_name, c.last_name
ORDER BY total_spent DESC
LIMIT 10
```

## Compare revenue in the festive months (October and November) of 2025 with the same months in 2024.

**Status:** ✅ ran  ·  20.7s

```sql
WITH festive_revenue AS (
    SELECT 
        strftime('%Y', o.order_date) AS order_year,
        strftime('%m', o.order_date) AS order_month,
        SUM(oi.quantity * oi.unit_price) AS revenue
    FROM orders o
    JOIN order_items oi ON o.order_id = oi.order_id
    WHERE o.status != 'cancelled'
        AND strftime('%Y', o.order_date) IN ('2024', '2025')
        AND strftime('%m', o.order_date) IN ('10', '11')
    GROUP BY strftime('%Y', o.order_date), strftime('%m', o.order_date)
)
SELECT 
    MAX(CASE WHEN order_year = '2024' AND order_month = '10' THEN revenue ELSE 0 END) AS oct_2024,
    MAX(CASE WHEN order_year = '2025' AND order_month = '10' THEN revenue ELSE 0 END) AS oct_2025,
    MAX(CASE WHEN order_year = '2024' AND order_month = '11' THEN revenue ELSE 0 END) AS nov_2024,
    MAX(CASE WHEN order_year = '2025' AND order_month = '11' THEN revenue ELSE 0 END) AS nov_2025
FROM festive_revenue
```

|    oct_2024 |    oct_2025 |    nov_2024 |    nov_2025 |
|------------:|------------:|------------:|------------:|
| 1.00503e+07 | 1.18556e+07 | 1.01769e+07 | 1.32645e+07 |
