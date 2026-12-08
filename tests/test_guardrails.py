import pytest

from app.guardrails import check_sql

ALLOWED = [
    "SELECT COUNT(*) FROM orders",
    "WITH m AS (SELECT strftime('%Y-%m', order_date) AS month FROM orders) SELECT month, COUNT(*) FROM m GROUP BY 1",
    "SELECT comment FROM reviews WHERE comment LIKE '%delete%' OR comment LIKE '%drop%'",  # words inside strings
    "SELECT AVG(julianday(delivered_date) - julianday(order_date)) FROM orders",
    "SELECT region FROM customers UNION SELECT category FROM products",
    "SELECT * FROM orders o JOIN customers c ON c.customer_id = o.customer_id LIMIT 5",
    "SELECT 100.0 * AVG(delivered_date > estimated_delivery_date) FROM orders",
]

BLOCKED = [
    ("DELETE FROM orders", "SELECT"),
    ("DROP TABLE customers", "SELECT"),
    ("UPDATE products SET price = 0", "SELECT"),
    ("INSERT INTO reviews VALUES (1, 'x', 5, '2025-01-01', 'hi')", "SELECT"),
    ("SELECT 1; DROP TABLE orders", "one SQL statement"),
    ("PRAGMA table_info(orders)", "SELECT"),
    ("ATTACH DATABASE 'evil.db' AS evil", "SELECT"),
    ("SELECT * FROM sqlite_master", "forbidden table"),
    ("SELECT load_extension('x')", "not allowed"),
    ("SELECT * FROM users", "forbidden table"),
    ("", "Empty"),
    ("SELEC * FRM orders", "SELECT"),  # garbage is still blocked (parsed as a non-query)
]


@pytest.mark.parametrize("sql", ALLOWED)
def test_allowed(sql):
    assert check_sql(sql) is None


@pytest.mark.parametrize("sql,reason", BLOCKED)
def test_blocked(sql, reason):
    msg = check_sql(sql)
    assert msg is not None and reason.lower() in msg.lower(), msg


def test_too_long():
    assert "too long" in check_sql("SELECT " + "1+" * 3000 + "1")
