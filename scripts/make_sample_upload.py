"""
Create data/samples/cafe_sales.csv: a small, deliberately messy file to try the
"upload your own data" feature with.

    python -m scripts.make_sample_upload

Messy on purpose, like a real export: prices as text ("₹1,250"), dates as
dd/mm/yyyy, headers with spaces and symbols, some blank ratings.
"""

from __future__ import annotations

import csv
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data" / "samples" / "cafe_sales.csv"

MENU = {  # item: (category, price in ₹)
    "Cappuccino": ("Coffee", 180), "Cold Brew": ("Coffee", 220), "Filter Coffee": ("Coffee", 90),
    "Masala Chai": ("Tea", 70), "Green Tea": ("Tea", 110), "Croissant": ("Bakery", 150),
    "Banana Bread": ("Bakery", 130), "Paneer Sandwich": ("Sandwich", 240), "Club Sandwich": ("Sandwich", 290),
    "Coffee Beans 250g": ("Retail", 650),
}
OUTLETS = {"Koramangala": 1.3, "Indiranagar": 1.15, "HSR Layout": 1.0, "Whitefield": 0.8}  # relative footfall
PAYMENTS = [("UPI", 0.62), ("Card", 0.25), ("Cash", 0.13)]


def main() -> None:
    rng = random.Random(7)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    d = date(2025, 1, 1)
    n = 1
    while d <= date(2025, 12, 31):
        weekend = d.weekday() >= 5
        monsoon = d.month in (7, 8)  # fewer walk-ins in the rains
        for outlet, w in OUTLETS.items():
            for _ in range(int(rng.gauss(4, 1.2) * w * (1.4 if weekend else 1) * (0.75 if monsoon else 1))):
                item = rng.choice(list(MENU))
                cat, price = MENU[item]
                qty = rng.choices([1, 2, 3, 4], [0.6, 0.25, 0.1, 0.05])[0]
                pay = rng.choices([p for p, _ in PAYMENTS], [w for _, w in PAYMENTS])[0]
                late_service = outlet == "Whitefield" and rng.random() < 0.35
                rating = "" if rng.random() < 0.3 else max(1, min(5, round(rng.gauss(3.3 if late_service else 4.3, 0.7))))
                rows.append([f"CF-{n:05d}", d.strftime("%d/%m/%Y"), outlet, item, cat, qty, f"₹{price:,}",
                             f"₹{price * qty:,}", pay, rating])
                n += 1
        d += timedelta(days=1)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Order ID", "Order Date", "Outlet", "Item", "Category", "Qty", "Unit Price (₹)",
                    "Total Amount", "Payment Mode", "Customer Rating"])
        w.writerows(rows)
    print(f"wrote {len(rows):,} rows to {OUT}")


if __name__ == "__main__":
    main()
