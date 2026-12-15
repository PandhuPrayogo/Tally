import json
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).parent / "data"
FORMULA_PREFIXES = ("=", "+", "-", "@")
REQUIRED_COLS = [
    "order_id", "order_date", "ship_date", "customer_id", "customer_name",
    "region", "sku_id", "category", "quantity", "unit_price", "unit_cost",
    "discount", "sales", "profit", "shipping_days",
]


def run_audit() -> None:
    clean_df = pd.read_csv(DATA_DIR / "cleaned_retail_orders.csv")
    receipt = json.loads((DATA_DIR / "cleaning_receipt.json").read_text(encoding="utf-8"))

    assert list(clean_df.columns) == REQUIRED_COLS, "Column contract mismatch"
    assert clean_df[REQUIRED_COLS].isna().sum().sum() == 0, "Unexpected NULLs in clean dataset"
    assert clean_df.duplicated(subset=["order_id", "sku_id"]).sum() == 0, "Duplicate order lines remain"

    total_accounted = receipt["clean_rows"] + receipt["duplicates_removed"] + receipt["quarantined_rows"]
    assert total_accounted == receipt["raw_rows"], "Row conservation check failed"

    assert (clean_df["quantity"] > 0).all(), "Non-positive quantity found"
    assert (clean_df["shipping_days"] >= 0).all(), "Negative shipping_days found"
    assert ((clean_df["discount"] >= 0) & (clean_df["discount"] <= 0.8)).all(), "Discount out of bounds"

    for col in ("customer_name", "region", "category"):
        unsafe = clean_df[col].astype(str).str.startswith(FORMULA_PREFIXES).any()
        assert not unsafe, f"Unescaped spreadsheet formula prefix in {col}"

    recalc_sales = (clean_df["quantity"] * clean_df["unit_price"] * (1.0 - clean_df["discount"])).round(2)
    recalc_profit = (recalc_sales - (clean_df["quantity"] * clean_df["unit_cost"])).round(2)
    assert abs(clean_df["sales"].sum() - recalc_sales.sum()) < 0.01, "Sales reconciliation mismatch"
    assert abs(clean_df["profit"].sum() - recalc_profit.sum()) < 0.01, "Profit reconciliation mismatch"

    print(
        f"AUDIT PASS | clean_rows={len(clean_df)} | "
        f"total_sales={clean_df['sales'].sum():,.2f} | "
        f"total_profit={clean_df['profit'].sum():,.2f}"
    )


if __name__ == "__main__":
    run_audit()
