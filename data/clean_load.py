"""
Phase 1 - Step 2: clean the raw CSVs and load them into a SQLite database.

Every fix is counted and written to reports/data_quality.md, so you can show a
recruiter exactly what was wrong with the data and what you did about it.
"""

from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "askdata.db"
REPORT = ROOT / "reports" / "data_quality.md"

CITY_ALIASES = {"bangalore": "Bengaluru", "gurgaon": "Gurugram"}

SCHEMA = """
CREATE TABLE customers (
    customer_id         TEXT PRIMARY KEY,
    first_name          TEXT NOT NULL,
    last_name           TEXT NOT NULL,
    email               TEXT,                 -- NULL when the customer never gave one
    city                TEXT NOT NULL,
    state               TEXT NOT NULL,
    region              TEXT NOT NULL,        -- North, South, East, West, North-East
    signup_date         DATE NOT NULL,
    acquisition_channel TEXT NOT NULL,        -- organic, paid_ads, social, referral, email
    segment             TEXT NOT NULL         -- Consumer, Corporate, Small Business
);
CREATE TABLE products (
    product_id   TEXT PRIMARY KEY,
    product_name TEXT NOT NULL,
    category     TEXT NOT NULL,
    price        REAL NOT NULL,               -- list price in INR
    cost         REAL NOT NULL                -- our cost in INR
);
CREATE TABLE orders (
    order_id                TEXT PRIMARY KEY,
    customer_id             TEXT NOT NULL REFERENCES customers(customer_id),
    order_date              DATE NOT NULL,
    status                  TEXT NOT NULL,    -- delivered, shipped, cancelled, returned
    channel                 TEXT NOT NULL,    -- app, web, mweb
    shipped_date            DATE,
    delivered_date          DATE,             -- NULL if not delivered or tracking missing
    estimated_delivery_date DATE NOT NULL
);
CREATE TABLE order_items (
    order_item_id INTEGER PRIMARY KEY,
    order_id      TEXT NOT NULL REFERENCES orders(order_id),
    product_id    TEXT NOT NULL REFERENCES products(product_id),
    quantity      INTEGER NOT NULL CHECK (quantity > 0),
    unit_price    REAL NOT NULL,              -- price actually paid per unit (after discount), INR
    discount_pct  INTEGER NOT NULL
);
CREATE TABLE payments (
    payment_id   INTEGER PRIMARY KEY,
    order_id     TEXT NOT NULL REFERENCES orders(order_id),
    payment_type TEXT NOT NULL,               -- UPI, Credit Card, Debit Card, Cash on Delivery, Net Banking, Wallet
    installments INTEGER NOT NULL,
    amount       REAL NOT NULL                -- INR
);
CREATE TABLE reviews (
    review_id   INTEGER PRIMARY KEY,
    order_id    TEXT NOT NULL REFERENCES orders(order_id),
    score       INTEGER NOT NULL CHECK (score BETWEEN 1 AND 5),
    review_date DATE NOT NULL,
    comment     TEXT
);
CREATE INDEX idx_orders_customer ON orders(customer_id);
CREATE INDEX idx_orders_date ON orders(order_date);
CREATE INDEX idx_items_order ON order_items(order_id);
CREATE INDEX idx_items_product ON order_items(product_id);
CREATE INDEX idx_payments_order ON payments(order_id);
CREATE INDEX idx_reviews_order ON reviews(order_id);
"""


def _parse_mixed_date(s: pd.Series) -> pd.Series:
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    dmy = pd.to_datetime(s, format="%d/%m/%Y", errors="coerce")
    return iso.fillna(dmy).dt.date


def _parse_price(v: str) -> float:
    return float(re.sub(r"[^0-9.]", "", str(v).replace("Rs.", "")))


def clean(raw: dict[str, pd.DataFrame]) -> tuple[dict[str, pd.DataFrame], list[str]]:
    log: list[str] = []
    t = {k: v.copy() for k, v in raw.items()}

    # --- customers ---
    c = t["customers"]
    n = len(c)
    c = c.drop_duplicates()
    log.append(f"customers: removed {n - len(c)} exact duplicate rows")
    before = c.city.copy()
    c["city"] = c.city.str.strip().str.title()
    c["city"] = c.city.map(lambda x: CITY_ALIASES.get(x.lower(), x))
    log.append(f"customers: standardised {(before != c.city).sum()} city values (whitespace, casing, old names)")
    before = c.state.copy()
    c["state"] = c.state.str.strip().str.title().str.replace(" And ", " and ")
    log.append(f"customers: standardised {(before != c.state).sum()} state values")
    raw_dates = c.signup_date.copy()
    c["signup_date"] = _parse_mixed_date(c.signup_date)
    log.append(f"customers: converted {raw_dates.str.contains('/').sum()} DD/MM/YYYY dates to ISO format")
    log.append(f"customers: {c.email.isna().sum()} rows have no email (kept, set to NULL)")
    t["customers"] = c

    # --- products ---
    p = t["products"]
    n_txt = p.price.astype(str).str.contains("Rs").sum()
    p["price"] = p.price.map(_parse_price)
    log.append(f"products: parsed {n_txt} prices stored as text like 'Rs. 1,299.00'")
    t["products"] = p

    # --- orders ---
    o = t["orders"]
    n_upper = (o.status != o.status.str.lower()).sum()
    o["status"] = o.status.str.lower()
    log.append(f"orders: lower-cased {n_upper} inconsistent status values")
    o["order_date"] = pd.to_datetime(o.order_date).dt.date
    log.append("orders: dropped time-of-day from order_date (analysis is daily)")
    missing = ((o.status == "delivered") & o.delivered_date.isna()).sum()
    log.append(f"orders: {missing} delivered orders have no delivered_date (tracking gap; kept as NULL, "
               "excluded from delivery-time analysis)")
    t["orders"] = o

    # --- order items ---
    oi = t["order_items"]
    neg = (oi.quantity <= 0).sum()
    oi["quantity"] = oi.quantity.abs()
    log.append(f"order_items: fixed {neg} negative quantities (sign error at data entry)")
    t["order_items"] = oi

    return t, log


def load(tables: dict[str, pd.DataFrame], db_path: Path = DB_PATH) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    con = sqlite3.connect(db_path)
    con.executescript(SCHEMA)
    for name in ["customers", "products", "orders", "order_items", "payments", "reviews"]:
        df = tables[name]
        cols = [r[1] for r in con.execute(f"PRAGMA table_info({name})")]
        df[cols].to_sql(name, con, if_exists="append", index=False)
    con.commit()
    con.close()


def main() -> None:
    raw = {p.stem: pd.read_csv(p) for p in RAW_DIR.glob("*.csv")}
    tables, log = clean(raw)
    load(tables)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Data quality report", "", "Generated by `data/clean_load.py`.", "",
             "| Table | Rows loaded |", "|---|---|"]
    lines += [f"| {k} | {len(v):,} |" for k, v in tables.items()]
    lines += ["", "## Fixes applied", ""] + [f"- {entry}" for entry in log]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(log))
    print(f"\nLoaded into {DB_PATH.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
