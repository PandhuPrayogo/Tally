import sqlite3
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "data" / "tally.db"
ASSETS_DIR = BASE_DIR / "assets"
ASSETS_DIR.mkdir(exist_ok=True)


def generate_charts() -> None:
    conn = sqlite3.connect(f"file:{DB_PATH.resolve().as_posix()}?mode=ro", uri=True)
    try:
        monthly = pd.read_sql_query(
            """
            SELECT strftime('%Y-%m', order_date) AS month,
                   ROUND(SUM(sales) / 1000.0, 1) AS sales_k,
                   ROUND(100.0 * SUM(profit) / NULLIF(SUM(sales), 0), 2) AS margin_pct
            FROM retail_orders
            GROUP BY 1
            ORDER BY 1
            """,
            conn,
        )
        furn = pd.read_sql_query(
            """
            SELECT strftime('%Y-%m', order_date) AS month,
                   ROUND(100.0 * AVG(discount), 2) AS avg_disc_pct,
                   ROUND(100.0 * SUM(profit) / NULLIF(SUM(sales), 0), 2) AS margin_pct
            FROM retail_orders
            WHERE category = 'Furniture'
            GROUP BY 1
            ORDER BY 1
            """,
            conn,
        )
    finally:
        conn.close()

    plt.rcParams.update({"font.size": 10, "axes.edgecolor": "#D1D5DB", "axes.linewidth": 0.8})

    fig, ax1 = plt.subplots(figsize=(7.2, 3.4), dpi=160)
    ax1.bar(monthly["month"], monthly["sales_k"], color="#CBD5E1", label="Sales ($K)")
    ax1.set_ylabel("Net Sales ($K)", color="#334155")
    ax1.tick_params(axis="x", rotation=35)
    ax2 = ax1.twinx()
    ax2.plot(monthly["month"], monthly["margin_pct"], color="#0F766E", marker="o", linewidth=2.2, label="Gross Margin %")
    ax2.set_ylabel("Gross Margin (%)", color="#0F766E")
    ax2.set_ylim(20, 38)
    ax1.set_title("Monthly Net Sales ($K) vs Overall Gross Margin (%)", loc="left", fontweight="bold", color="#111827")
    fig.tight_layout()
    fig.savefig(ASSETS_DIR / "monthly_margin_trend.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7.2, 3.4), dpi=160)
    colors = ["#DC2626" if m == "2026-11" else "#0F766E" for m in furn["month"]]
    bars = ax.bar(furn["month"], furn["margin_pct"], color=colors)
    ax.axhline(25.0, color="#6B7280", linestyle="--", linewidth=1, label="25% Target Floor")
    ax.set_ylabel("Furniture Gross Margin (%)")
    ax.set_ylim(0, 38)
    ax.tick_params(axis="x", rotation=35)
    ax.set_title("Furniture Gross Margin by Month (Nov Drop to 14.48% on 21.51% Avg Discount)", loc="left", fontweight="bold", color="#111827")
    for bar, val in zip(bars, furn["margin_pct"]):
        ax.text(bar.get_x() + bar.get_width() / 2, val + 0.8, f"{val:.1f}%", ha="center", va="bottom", fontsize=8, color="#111827")
    ax.legend(frameon=False, loc="upper right")
    fig.tight_layout()
    fig.savefig(ASSETS_DIR / "nov_furniture_discount.png")
    plt.close(fig)


if __name__ == "__main__":
    generate_charts()
    print("Generated charts in assets/")
