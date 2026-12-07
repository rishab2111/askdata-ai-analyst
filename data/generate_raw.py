"""
Phase 1 - Step 1: generate a realistic (and deliberately messy) e-commerce dataset.

Why synthetic?  Real datasets need a login to download and come with licence
questions.  A seeded generator is reproducible: anyone who clones the repo gets
exactly the same data with `python -m data.build`.

The data has *business stories hidden inside it* so the analysis has something
real to find:
  * Festive season (Oct-Nov, Diwali) sales spike.
  * North-East and J&K deliveries are slow, and late deliveries get bad reviews.
  * Electronics brings the most revenue, Fashion the most orders.
  * Customers acquired through 'referral' come back more often.

It is also *dirty on purpose* (like real company data), so Phase 1 can show
data cleaning:
  * duplicate customer rows, messy city/state spelling and whitespace
  * prices stored as text like "Rs. 1,299.00"
  * mixed date formats, missing delivery dates, a few negative quantities
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
RAW_DIR = Path(__file__).parent / "raw"

N_CUSTOMERS = 5000
N_ORDERS = 22000
START = date(2024, 1, 1)
END = date(2025, 12, 31)

# (city, state, region, delivery_days_mean)
CITIES = [
    ("Mumbai", "Maharashtra", "West", 3), ("Pune", "Maharashtra", "West", 3),
    ("Ahmedabad", "Gujarat", "West", 4), ("Surat", "Gujarat", "West", 4),
    ("Delhi", "Delhi", "North", 3), ("Gurugram", "Haryana", "North", 3),
    ("Jaipur", "Rajasthan", "North", 5), ("Lucknow", "Uttar Pradesh", "North", 5),
    ("Chandigarh", "Punjab", "North", 4), ("Srinagar", "Jammu and Kashmir", "North", 9),
    ("Bengaluru", "Karnataka", "South", 3), ("Chennai", "Tamil Nadu", "South", 3),
    ("Hyderabad", "Telangana", "South", 3), ("Kochi", "Kerala", "South", 5),
    ("Kolkata", "West Bengal", "East", 4), ("Bhubaneswar", "Odisha", "East", 6),
    ("Patna", "Bihar", "East", 7), ("Guwahati", "Assam", "North-East", 9),
    ("Shillong", "Meghalaya", "North-East", 10), ("Imphal", "Manipur", "North-East", 11),
]
CITY_WEIGHTS = np.array([12, 7, 6, 4, 12, 6, 4, 5, 3, 1.5, 11, 8, 8, 3, 6, 2, 3, 2, 1, 1], dtype=float)

# category -> (price_low, price_high, margin, popularity)
CATEGORIES = {
    "Electronics": (2500, 60000, 0.12, 14),
    "Fashion": (300, 4000, 0.45, 26),
    "Home & Kitchen": (250, 9000, 0.35, 16),
    "Beauty": (150, 2500, 0.50, 14),
    "Books": (120, 1200, 0.30, 10),
    "Sports": (400, 12000, 0.30, 8),
    "Toys": (200, 4000, 0.40, 7),
    "Grocery": (50, 1500, 0.15, 5),
}
ADJ = ["Classic", "Smart", "Premium", "Eco", "Ultra", "Pro", "Lite", "Max", "Urban", "Royal"]
NOUN = {
    "Electronics": ["Phone", "Laptop", "Earbuds", "Smartwatch", "Tablet", "Speaker", "Monitor", "Camera"],
    "Fashion": ["Kurta", "Saree", "Sneakers", "Jeans", "T-Shirt", "Jacket", "Handbag", "Sunglasses"],
    "Home & Kitchen": ["Mixer", "Cookware Set", "Bedsheet", "Lamp", "Air Fryer", "Water Bottle", "Curtains"],
    "Beauty": ["Face Wash", "Serum", "Lipstick", "Perfume", "Sunscreen", "Hair Oil"],
    "Books": ["Novel", "Cookbook", "Exam Guide", "Comic", "Biography"],
    "Sports": ["Cricket Bat", "Yoga Mat", "Football", "Dumbbells", "Cycle", "Badminton Racket"],
    "Toys": ["Puzzle", "Board Game", "RC Car", "Doll", "Building Blocks"],
    "Grocery": ["Basmati Rice", "Green Tea", "Dry Fruits", "Coffee", "Spices Box"],
}
FIRST = ["Aarav", "Vivaan", "Aditya", "Diya", "Ananya", "Ishaan", "Kabir", "Meera", "Rohan", "Saanvi",
         "Arjun", "Priya", "Neha", "Rahul", "Sneha", "Vikram", "Pooja", "Karan", "Riya", "Aman",
         "Tanvi", "Farhan", "Zoya", "Harpreet", "Lakshmi", "Suresh", "Nikhil", "Divya", "Imran", "Kavya"]
LAST = ["Sharma", "Verma", "Iyer", "Reddy", "Patel", "Singh", "Gupta", "Khan", "Das", "Nair",
        "Mehta", "Joshi", "Bose", "Kapoor", "Rao", "Chatterjee", "Pillai", "Gill", "Mishra", "Kumar"]
CHANNELS = ["organic", "paid_ads", "social", "referral", "email"]
SEGMENTS = ["Consumer", "Corporate", "Small Business"]
PAYMENT_TYPES = ["UPI", "Credit Card", "Debit Card", "Cash on Delivery", "Net Banking", "Wallet"]

GOOD_COMMENTS = ["Great product!", "Fast delivery, loved it", "Value for money", "Exactly as described", "Very happy"]
OK_COMMENTS = ["Okay product", "Average quality", "Packaging could be better", ""]
BAD_COMMENTS = ["Delivery was very late", "Product damaged", "Not as shown", "Took forever to arrive", "Poor quality"]


def _rand_dates(rng: np.random.Generator, n: int) -> list[date]:
    """Order dates with growth over time, weekend bumps and a Diwali spike."""
    days = pd.date_range(START, END, freq="D")
    t = np.arange(len(days))
    weight = 1.0 + t / len(days) * 0.6  # business grows ~60% over two years
    month = days.month.values
    weight *= np.where(np.isin(month, [10, 11]), 1.9, 1.0)  # festive season
    weight *= np.where(month == 3, 0.85, 1.0)  # end of financial year dip
    weight *= np.where(days.dayofweek.values >= 5, 1.15, 1.0)
    weight /= weight.sum()
    picks = rng.choice(len(days), size=n, p=weight)
    return [days[i].date() for i in picks]


def build(seed: int = SEED) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)

    # ---------- products ----------
    products = []
    pid = 1
    for cat, (lo, hi, margin, _) in CATEGORIES.items():
        for _ in range(30):
            name = f"{rng.choice(ADJ)} {rng.choice(NOUN[cat])}"
            price = round(float(np.exp(rng.uniform(np.log(lo), np.log(hi)))), -1) - 1
            cost = round(price * (1 - margin * rng.uniform(0.7, 1.3)), 2)
            products.append((f"P{pid:04d}", name, cat, price, cost))
            pid += 1
    products = pd.DataFrame(products, columns=["product_id", "product_name", "category", "price", "cost"])

    # ---------- customers ----------
    city_idx = rng.choice(len(CITIES), size=N_CUSTOMERS, p=CITY_WEIGHTS / CITY_WEIGHTS.sum())
    signup = [START + timedelta(days=int(d)) for d in rng.integers(0, (END - START).days - 30, N_CUSTOMERS)]
    channel = rng.choice(CHANNELS, size=N_CUSTOMERS, p=[0.35, 0.25, 0.18, 0.12, 0.10])
    customers = pd.DataFrame({
        "customer_id": [f"C{i:05d}" for i in range(1, N_CUSTOMERS + 1)],
        "first_name": rng.choice(FIRST, N_CUSTOMERS),
        "last_name": rng.choice(LAST, N_CUSTOMERS),
        "city": [CITIES[i][0] for i in city_idx],
        "state": [CITIES[i][1] for i in city_idx],
        "region": [CITIES[i][2] for i in city_idx],
        "signup_date": signup,
        "acquisition_channel": channel,
        "segment": rng.choice(SEGMENTS, N_CUSTOMERS, p=[0.75, 0.10, 0.15]),
    })
    customers["email"] = (customers.first_name.str.lower() + "." + customers.last_name.str.lower()
                          + customers.customer_id.str[1:] + "@example.com")

    # Referral customers order more often (loyalty story)
    loyalty = np.where(channel == "referral", 2.2, np.where(channel == "paid_ads", 0.8, 1.0))
    loyalty *= rng.gamma(1.5, 1.0, N_CUSTOMERS)

    # ---------- orders ----------
    order_dates = sorted(_rand_dates(rng, N_ORDERS))
    signup_arr = np.array([np.datetime64(d) for d in customers.signup_date])
    orders, items, payments, reviews = [], [], [], []
    cat_names = list(CATEGORIES)
    cat_pop = np.array([CATEGORIES[c][3] for c in cat_names], dtype=float)
    prod_by_cat = {c: products[products.category == c].reset_index(drop=True) for c in cat_names}
    item_id = pay_id = rev_id = 1

    for oid, od in enumerate(order_dates, start=1):
        eligible = np.where(signup_arr <= np.datetime64(od))[0]
        if len(eligible) == 0:
            eligible = np.arange(50)
        w = loyalty[eligible]
        cidx = eligible[rng.choice(len(eligible), p=w / w.sum())]
        cust = customers.iloc[cidx]
        mean_days = CITIES[[c[0] for c in CITIES].index(cust.city)][3]
        festive = od.month in (10, 11)
        est_days = mean_days + 2
        r = rng.random()
        status = "delivered" if r < 0.91 else ("cancelled" if r < 0.96 else ("returned" if r < 0.985 else "shipped"))
        ship = od + timedelta(days=int(rng.integers(0, 3)))
        delay = rng.gamma(2.0, mean_days / 2.0) * (1.35 if festive else 1.0)
        delivered = ship + timedelta(days=max(1, int(round(delay))))
        if od > END - timedelta(days=10) and status == "delivered":
            status = "shipped"
        order_channel = rng.choice(["app", "web", "mweb"], p=[0.55, 0.30, 0.15])

        orders.append({
            "order_id": f"O{oid:06d}", "customer_id": cust.customer_id, "order_date": od,
            "status": status, "channel": order_channel,
            "shipped_date": ship if status != "cancelled" else None,
            "delivered_date": delivered if status in ("delivered", "returned") else None,
            "estimated_delivery_date": od + timedelta(days=est_days),
        })

        n_items = int(rng.choice([1, 1, 1, 2, 2, 3, 4]))
        total = 0.0
        for _ in range(n_items):
            cat = cat_names[rng.choice(len(cat_names), p=cat_pop / cat_pop.sum())]
            prod = prod_by_cat[cat].iloc[int(rng.integers(0, len(prod_by_cat[cat])))]
            qty = int(rng.choice([1, 1, 1, 2, 3])) if cat != "Electronics" else 1
            discount = float(rng.choice([0, 0, 0.05, 0.1, 0.2])) + (0.1 if festive else 0.0)
            unit_price = round(prod.price * (1 - discount), 2)
            items.append({"order_item_id": item_id, "order_id": f"O{oid:06d}", "product_id": prod.product_id,
                          "quantity": qty, "unit_price": unit_price, "discount_pct": round(discount * 100)})
            total += unit_price * qty
            item_id += 1

        if status != "cancelled":
            ptype = rng.choice(PAYMENT_TYPES, p=[0.45, 0.17, 0.12, 0.14, 0.05, 0.07])
            inst = int(rng.choice([1, 3, 6, 9, 12])) if ptype == "Credit Card" and total > 10000 else 1
            payments.append({"payment_id": pay_id, "order_id": f"O{oid:06d}", "payment_type": ptype,
                             "installments": inst, "amount": round(total, 2)})
            pay_id += 1

        if status in ("delivered", "returned") and rng.random() < 0.62:
            late_days = (delivered - (od + timedelta(days=est_days))).days
            base = 4.4 - 0.32 * max(0, late_days) - (1.5 if status == "returned" else 0)
            score = int(np.clip(round(rng.normal(base, 0.8)), 1, 5))
            comment = rng.choice(GOOD_COMMENTS if score >= 4 else OK_COMMENTS if score == 3 else BAD_COMMENTS)
            reviews.append({"review_id": rev_id, "order_id": f"O{oid:06d}", "score": score,
                            "review_date": delivered + timedelta(days=int(rng.integers(0, 6))),
                            "comment": comment})
            rev_id += 1

    return {
        "customers": customers, "products": products, "orders": pd.DataFrame(orders),
        "order_items": pd.DataFrame(items), "payments": pd.DataFrame(payments),
        "reviews": pd.DataFrame(reviews),
    }


def make_messy(tables: dict[str, pd.DataFrame], seed: int = SEED) -> dict[str, pd.DataFrame]:
    """Inject the kind of problems real exports have."""
    rng = np.random.default_rng(seed + 1)
    t = {k: v.copy() for k, v in tables.items()}

    c = t["customers"]
    # messy casing / whitespace / spelling in location columns
    idx = rng.choice(len(c), 600, replace=False)
    c.loc[idx[:200], "city"] = c.loc[idx[:200], "city"].str.upper()
    c.loc[idx[200:400], "city"] = "  " + c.loc[idx[200:400], "city"] + " "
    c.loc[idx[400:], "state"] = c.loc[idx[400:], "state"].str.lower()
    # old city names still used by some systems
    for new, old in [("bengaluru", "Bangalore"), ("gurugram", "Gurgaon")]:
        mask = (c.city.str.strip().str.lower() == new) & (rng.random(len(c)) < 0.3)
        c.loc[mask, "city"] = old
    # missing emails
    c.loc[rng.choice(len(c), 120, replace=False), "email"] = None
    # mixed date formats
    c["signup_date"] = [d.strftime("%d/%m/%Y") if rng.random() < 0.25 else d.isoformat() for d in c.signup_date]
    # exact duplicate rows (double export)
    c = pd.concat([c, c.sample(75, random_state=seed)], ignore_index=True)
    t["customers"] = c

    p = t["products"]
    p["price"] = ["Rs. {:,.2f}".format(x) if rng.random() < 0.4 else f"{x:.2f}" for x in p.price]
    t["products"] = p

    oi = t["order_items"]
    bad = rng.choice(len(oi), 40, replace=False)
    oi.loc[bad, "quantity"] = -oi.loc[bad, "quantity"]  # data-entry errors
    t["order_items"] = oi

    o = t["orders"]
    o["order_date"] = [datetime.combine(d, datetime.min.time()).replace(
        hour=int(rng.integers(0, 24)), minute=int(rng.integers(0, 60))).strftime("%Y-%m-%d %H:%M:%S") for d in o.order_date]
    lost = o.index[(o.status == "delivered")].to_series().sample(150, random_state=seed)
    o.loc[lost, "delivered_date"] = None  # tracking system missed these
    o["status"] = [s.upper() if rng.random() < 0.05 else s for s in o.status]
    t["orders"] = o
    return t


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    tables = make_messy(build())
    for name, df in tables.items():
        df.to_csv(RAW_DIR / f"{name}.csv", index=False)
        print(f"wrote data/raw/{name}.csv  ({len(df):,} rows)")


if __name__ == "__main__":
    main()
