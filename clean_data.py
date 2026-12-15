import hashlib
import json
import sys
from pathlib import Path

import openpyxl
import pandas as pd

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"

CATEGORY_ALIASES = {
    "furniture": "Furniture",
    "furnitur": "Furniture",
    "office supplies": "Office Supplies",
    "technology": "Technology",
    "tech": "Technology",
}

FORMULA_PREFIXES = ("=", "+", "-", "@")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_mixed_date(val: str) -> pd.Timestamp:
    s = str(val).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d"):
        try:
            return pd.to_datetime(s, format=fmt)
        except ValueError:
            continue
    return pd.NaT


def sanitize_cell(val: object) -> tuple[object, bool]:
    # Prefix spreadsheet formula triggers with an apostrophe to prevent CSV/Excel injection.
    if isinstance(val, str) and val.startswith(FORMULA_PREFIXES):
        return f"'{val}", True
    return val, False


def export_excel_with_kpi(df: pd.DataFrame, out_xlsx: Path) -> None:
    wb = openpyxl.Workbook()
    ws_data = wb.active
    ws_data.title = "cleaned_orders"
    ws_data.append(list(df.columns))
    for row in df.itertuples(index=False, name=None):
        ws_data.append(list(row))

    ws_kpi = wb.create_sheet("kpi_summary")
    ws_kpi.append(["Category", "Order Count", "Total Sales", "Total Profit", "Gross Margin %", "Avg Discount"])
    last_row = len(df) + 1
    for idx, cat in enumerate(sorted(df["category"].unique()), start=2):
        ws_kpi.append([
            cat,
            f'=COUNTIFS(cleaned_orders!$H$2:$H${last_row}, A{idx})',
            f'=SUMIFS(cleaned_orders!$M$2:$M${last_row}, cleaned_orders!$H$2:$H${last_row}, A{idx})',
            f'=SUMIFS(cleaned_orders!$N$2:$N${last_row}, cleaned_orders!$H$2:$H${last_row}, A{idx})',
            f'=IF(C{idx}=0, 0, D{idx}/C{idx})',
            f'=AVERAGEIFS(cleaned_orders!$L$2:$L${last_row}, cleaned_orders!$H$2:$H${last_row}, A{idx})',
        ])

    ws_kpi.append([
        "TOTAL",
        f"=SUM(B2:B{idx})",
        f"=SUM(C2:C{idx})",
        f"=SUM(D2:D{idx})",
        f"=IF(C{idx+1}=0, 0, D{idx+1}/C{idx+1})",
        f"=AVERAGE(cleaned_orders!$L$2:$L${last_row})",
    ])
    wb.save(out_xlsx)


def clean_dataset(raw_path: Path) -> dict:
    raw_df = pd.read_csv(raw_path, dtype=str)
    raw_count = len(raw_df)

    df = raw_df.copy()
    for col in df.columns:
        df[col] = df[col].fillna("").str.strip()

    formula_escaped = 0
    for col in ("customer_name", "region", "category"):
        sanitized = df[col].map(sanitize_cell)
        df[col] = sanitized.map(lambda t: t[0])
        formula_escaped += int(sanitized.map(lambda t: t[1]).sum())

    before_dedup = len(df)
    df = df.drop_duplicates(subset=["order_id", "sku_id"], keep="first").copy()
    duplicates_removed = before_dedup - len(df)

    df["category"] = (
        df["category"]
        .str.replace(r"\s+", " ", regex=True)
        .str.lower()
        .map(CATEGORY_ALIASES)
    )

    df["order_date"] = df["order_date"].map(parse_mixed_date)
    df["ship_date"] = df["ship_date"].map(parse_mixed_date)
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce")
    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce")
    df["unit_cost"] = pd.to_numeric(df["unit_cost"], errors="coerce")

    missing_discount = int((df["discount"] == "").sum())
    df["discount"] = pd.to_numeric(df["discount"].replace("", "0.0"), errors="coerce")

    bad_mask = (
        df["order_date"].isna()
        | df["ship_date"].isna()
        | (df["ship_date"] < df["order_date"])
        | df["category"].isna()
        | df["quantity"].isna()
        | (df["quantity"] <= 0)
        | df["unit_price"].isna()
        | (df["unit_price"] <= 0)
        | df["unit_cost"].isna()
        | (df["unit_cost"] <= 0)
        | df["discount"].isna()
        | (df["discount"] < 0)
        | (df["discount"] > 0.8)
    )

    quarantine_df = df[bad_mask].copy()
    clean_df = df[~bad_mask].copy()

    clean_df["quantity"] = clean_df["quantity"].astype(int)
    clean_df["sales"] = (clean_df["quantity"] * clean_df["unit_price"] * (1.0 - clean_df["discount"])).round(2)
    clean_df["profit"] = (clean_df["sales"] - (clean_df["quantity"] * clean_df["unit_cost"])).round(2)
    clean_df["shipping_days"] = (clean_df["ship_date"] - clean_df["order_date"]).dt.days.astype(int)
    clean_df["order_date"] = clean_df["order_date"].dt.strftime("%Y-%m-%d")
    clean_df["ship_date"] = clean_df["ship_date"].dt.strftime("%Y-%m-%d")

    clean_path = DATA_DIR / "cleaned_retail_orders.csv"
    quarantine_path = DATA_DIR / "quarantine_rows.csv"
    xlsx_path = DATA_DIR / "tally_sheets_ready.xlsx"
    receipt_path = DATA_DIR / "cleaning_receipt.json"

    clean_df.to_csv(clean_path, index=False)
    quarantine_df.to_csv(quarantine_path, index=False)
    export_excel_with_kpi(clean_df, xlsx_path)

    receipt = {
        "raw_rows": raw_count,
        "duplicates_removed": duplicates_removed,
        "quarantined_rows": len(quarantine_df),
        "clean_rows": len(clean_df),
        "missing_discount_filled": missing_discount,
        "formula_cells_neutralized": formula_escaped,
        "raw_sha256": sha256_file(raw_path),
        "clean_sha256": sha256_file(clean_path),
    }
    receipt_path.write_text(json.dumps(receipt, indent=2), encoding="utf-8")
    return receipt


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA_DIR / "raw_retail_orders.csv"
    result = clean_dataset(src)
    print(json.dumps(result, indent=2))
