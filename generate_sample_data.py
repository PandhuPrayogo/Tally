import csv
import random
from datetime import date, timedelta
from pathlib import Path

OUT_PATH = Path(__file__).parent / "data" / "raw_retail_orders.csv"

PRODUCTS = [
    ("SKU-1001", "Furniture", 220.0, 145.0),
    ("SKU-1002", "Furniture", 380.0, 260.0),
    ("SKU-2001", "Office Supplies", 18.0, 9.0),
    ("SKU-2002", "Office Supplies", 42.0, 21.0),
    ("SKU-3001", "Technology", 540.0, 350.0),
    ("SKU-3002", "Technology", 125.0, 72.0),
]

DIRTY_CATEGORIES = {
    "Furniture": ["Furniture", "furniture ", "Furnitur"],
    "Office Supplies": ["Office Supplies", "OFFICE SUPPLIES", "office  supplies"],
    "Technology": ["Technology", "tech", "TECHNOLOGY "],
}

REGIONS = ["West", "East", "Central", "South"]
CUSTOMERS = [f"CUST-{i:04d}" for i in range(1, 451)]


def format_mixed_date(d: date, rng: random.Random) -> str:
    roll = rng.random()
    if roll < 0.72:
        return d.isoformat()
    if roll < 0.90:
        return d.strftime("%d/%m/%Y")
    return d.strftime("%Y/%m/%d")


def generate(n_rows: int = 5000, seed: int = 42) -> Path:
    rng = random.Random(seed)
    start = date(2026, 1, 1)
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    rows = []

    for i in range(1, n_rows + 1):
        order_date = start + timedelta(days=rng.randint(0, 333))
        ship_lag = rng.randint(1, 7)
        ship_date = order_date + timedelta(days=ship_lag)
        sku, clean_cat, unit_price, unit_cost = rng.choice(PRODUCTS)
        region = rng.choice(REGIONS)
        cust_id = rng.choice(CUSTOMERS)
        cust_name = f"Customer {cust_id[-4:]}"
        qty = rng.randint(1, 8)
        # November Furniture promotions create a real margin drop for downstream analysis.
        if order_date.month == 11 and clean_cat == "Furniture":
            discount = rng.choice([0.15, 0.20, 0.25, 0.30])
        else:
            discount = rng.choice([0.0, 0.0, 0.05, 0.10, 0.15])

        cat_val = rng.choice(DIRTY_CATEGORIES[clean_cat]) if rng.random() < 0.14 else clean_cat
        disc_val = "" if rng.random() < 0.04 else f"{discount:.2f}"

        if rng.random() < 0.008:
            qty = rng.choice([0, -2])
        if rng.random() < 0.006:
            ship_date = order_date - timedelta(days=2)
        if i == 77:
            # Test vector for spreadsheet formula injection defense.
            cust_name = '=HYPERLINK("http://evil.local","promo")'

        rows.append([
            f"ORD-{i:06d}",
            format_mixed_date(order_date, rng),
            format_mixed_date(ship_date, rng),
            cust_id,
            cust_name,
            region,
            sku,
            cat_val,
            qty,
            f"{unit_price:.2f}",
            f"{unit_cost:.2f}",
            disc_val,
        ])

    # Inject exact duplicate rows to test deduplication accounting.
    rows.extend(rng.sample(rows, 180))
    rng.shuffle(rows)

    header = [
        "order_id", "order_date", "ship_date", "customer_id", "customer_name",
        "region", "sku_id", "category", "quantity", "unit_price", "unit_cost", "discount",
    ]
    with OUT_PATH.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)

    return OUT_PATH


if __name__ == "__main__":
    path = generate()
    print(f"Generated synthetic dirty retail dataset: {path}")
