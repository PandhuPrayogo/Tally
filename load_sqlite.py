import csv
import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
CSV_PATH = DATA_DIR / "cleaned_retail_orders.csv"
DB_PATH = DATA_DIR / "tally.db"
DICT_PATH = BASE_DIR / "DATA_DICTIONARY.md"

COLUMN_DOCS = {
    "order_id": ("TEXT", "Unique order identifier (`ORD-XXXXXX`). Part of composite PK."),
    "order_date": ("DATE", "ISO-8601 order date (`YYYY-MM-DD`). Mixed input formats standardized."),
    "ship_date": ("DATE", "ISO-8601 shipment date (`YYYY-MM-DD`). Enforced `ship_date >= order_date`."),
    "customer_id": ("TEXT", "Customer account identifier (`CUST-XXXX`)."),
    "customer_name": ("TEXT", "Customer display name. Leading formula chars escaped with apostrophe."),
    "region": ("TEXT", "Sales region (`West`, `East`, `Central`, `South`)."),
    "sku_id": ("TEXT", "Product SKU code (`SKU-XXXX`). Part of composite PK."),
    "category": ("TEXT", "Standardized product category (`Furniture`, `Office Supplies`, `Technology`)."),
    "quantity": ("INTEGER", "Units ordered. Enforced `quantity > 0`."),
    "unit_price": ("NUMERIC(10,2)", "List price per unit before discount. Enforced `unit_price > 0`."),
    "unit_cost": ("NUMERIC(10,2)", "Cost of goods sold per unit. Enforced `unit_cost > 0`."),
    "discount": ("NUMERIC(4,2)", "Discount fraction (`0.00` to `0.80`). Missing raw values default to `0.00`."),
    "sales": ("NUMERIC(12,2)", "Net revenue: `ROUND(quantity * unit_price * (1 - discount), 2)`."),
    "profit": ("NUMERIC(12,2)", "Gross profit: `ROUND(sales - (quantity * unit_cost), 2)`."),
    "shipping_days": ("INTEGER", "Fulfillment lead time in days: `ship_date - order_date`. Late SLA if `> 3`."),
}

SCHEMA_SQL = """
DROP TABLE IF EXISTS retail_orders;
CREATE TABLE retail_orders (
    order_id TEXT NOT NULL,
    order_date TEXT NOT NULL,
    ship_date TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    region TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    category TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price > 0),
    unit_cost REAL NOT NULL CHECK (unit_cost > 0),
    discount REAL NOT NULL CHECK (discount >= 0 AND discount <= 0.8),
    sales REAL NOT NULL,
    profit REAL NOT NULL,
    shipping_days INTEGER NOT NULL CHECK (shipping_days >= 0),
    PRIMARY KEY (order_id, sku_id),
    CHECK (ship_date >= order_date)
);
CREATE INDEX idx_retail_orders_date ON retail_orders (order_date);
CREATE INDEX idx_retail_orders_category ON retail_orders (category);
"""


def build_sqlite() -> dict:
    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA_SQL)

    with CSV_PATH.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        rows = [
            (
                r["order_id"], r["order_date"], r["ship_date"], r["customer_id"],
                r["customer_name"], r["region"], r["sku_id"], r["category"],
                int(r["quantity"]), float(r["unit_price"]), float(r["unit_cost"]),
                float(r["discount"]), float(r["sales"]), float(r["profit"]),
                int(r["shipping_days"]),
            )
            for r in reader
        ]

    conn.executemany(
        "INSERT INTO retail_orders VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        rows,
    )
    conn.commit()

    clean_rows, total_sales, total_profit = conn.execute(
        "SELECT COUNT(*), ROUND(SUM(sales), 2), ROUND(SUM(profit), 2) FROM retail_orders"
    ).fetchone()

    nov_furn = conn.execute(
        """
        SELECT ROUND(100.0 * AVG(discount), 2), ROUND(100.0 * SUM(profit) / SUM(sales), 2)
        FROM retail_orders
        WHERE strftime('%Y-%m', order_date) = '2026-11' AND category = 'Furniture'
        """
    ).fetchone()

    conn.close()

    receipt = json.loads((DATA_DIR / "cleaning_receipt.json").read_text(encoding="utf-8"))
    assert clean_rows == receipt["clean_rows"], "SQLite row count mismatch with cleaning_receipt.json"

    return {
        "sqlite_path": str(DB_PATH),
        "clean_rows": clean_rows,
        "total_sales": total_sales,
        "total_profit": total_profit,
        "nov_furniture_avg_discount_pct": nov_furn[0],
        "nov_furniture_margin_pct": nov_furn[1],
    }


def write_data_dictionary(stats: dict) -> None:
    receipt = json.loads((DATA_DIR / "cleaning_receipt.json").read_text(encoding="utf-8"))
    lines = [
        "# Data Dictionary: `retail_orders`",
        "",
        "Generated automatically from `load_sqlite.py` and `data/cleaning_receipt.json` so schema documentation stays synced with the active database.",
        "",
        "## Dataset Provenance",
        f"- Source fixture: `data/raw_retail_orders.csv` (synthetic retail orders, SHA-256 `{receipt['raw_sha256'][:16]}...`)",
        f"- Clean table rows: `{stats['clean_rows']}` (removed `{receipt['duplicates_removed']}` duplicates, quarantined `{receipt['quarantined_rows']}` invalid rows)",
        f"- Reconciled totals: Sales `{stats['total_sales']:,.2f}`, Profit `{stats['total_profit']:,.2f}`",
        "",
        "## Table Schema (`retail_orders`)",
        "",
        "| Column | SQL Type | Business Definition & Governance Rule |",
        "|---|---|---|",
    ]
    for col, (sql_type, desc) in COLUMN_DOCS.items():
        lines.append(f"| `{col}` | `{sql_type}` | {desc} |")

    lines.extend([
        "",
        "## Standard KPI Formulas",
        "- **Gross Margin %**: `SUM(profit) / NULLIF(SUM(sales), 0) * 100`",
        "- **Shipping SLA On-Time %**: `COUNT(shipping_days <= 3) / COUNT(*) * 100`",
        "- **Repeat Customer Rate %**: `COUNT(customers with >= 2 orders) / COUNT(distinct customers) * 100`",
        "",
        "## Security & Access Boundary",
        "- PostgreSQL analytics role `retail_ro` has `SELECT`-only permission on `retail_orders`.",
        "- Text fields are sanitized against spreadsheet formula injection (`=`, `+`, `-`, `@`) before CSV/Excel export.",
        "",
    ])
    DICT_PATH.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    summary = build_sqlite()
    write_data_dictionary(summary)
    print(json.dumps(summary, indent=2))
