# Data Dictionary: `retail_orders`

Generated automatically from `load_sqlite.py` and `data/cleaning_receipt.json` so schema documentation stays synced with the active database.

## Dataset Provenance
- Source fixture: `data/raw_retail_orders.csv` (synthetic retail orders, SHA-256 `1b0be06e8802f189...`)
- Clean table rows: `4933` (removed `180` duplicates, quarantined `67` invalid rows)
- Reconciled totals: Sales `4,485,300.10`, Profit `1,386,893.10`

## Table Schema (`retail_orders`)

| Column | SQL Type | Business Definition & Governance Rule |
|---|---|---|
| `order_id` | `TEXT` | Unique order identifier (`ORD-XXXXXX`). Part of composite PK. |
| `order_date` | `DATE` | ISO-8601 order date (`YYYY-MM-DD`). Mixed input formats standardized. |
| `ship_date` | `DATE` | ISO-8601 shipment date (`YYYY-MM-DD`). Enforced `ship_date >= order_date`. |
| `customer_id` | `TEXT` | Customer account identifier (`CUST-XXXX`). |
| `customer_name` | `TEXT` | Customer display name. Leading formula chars escaped with apostrophe. |
| `region` | `TEXT` | Sales region (`West`, `East`, `Central`, `South`). |
| `sku_id` | `TEXT` | Product SKU code (`SKU-XXXX`). Part of composite PK. |
| `category` | `TEXT` | Standardized product category (`Furniture`, `Office Supplies`, `Technology`). |
| `quantity` | `INTEGER` | Units ordered. Enforced `quantity > 0`. |
| `unit_price` | `NUMERIC(10,2)` | List price per unit before discount. Enforced `unit_price > 0`. |
| `unit_cost` | `NUMERIC(10,2)` | Cost of goods sold per unit. Enforced `unit_cost > 0`. |
| `discount` | `NUMERIC(4,2)` | Discount fraction (`0.00` to `0.80`). Missing raw values default to `0.00`. |
| `sales` | `NUMERIC(12,2)` | Net revenue: `ROUND(quantity * unit_price * (1 - discount), 2)`. |
| `profit` | `NUMERIC(12,2)` | Gross profit: `ROUND(sales - (quantity * unit_cost), 2)`. |
| `shipping_days` | `INTEGER` | Fulfillment lead time in days: `ship_date - order_date`. Late SLA if `> 3`. |

## Standard KPI Formulas
- **Gross Margin %**: `SUM(profit) / NULLIF(SUM(sales), 0) * 100`
- **Shipping SLA On-Time %**: `COUNT(shipping_days <= 3) / COUNT(*) * 100`
- **Repeat Customer Rate %**: `COUNT(customers with >= 2 orders) / COUNT(distinct customers) * 100`

## Security & Access Boundary
- PostgreSQL analytics role `retail_ro` has `SELECT`-only permission on `retail_orders`.
- Text fields are sanitized against spreadsheet formula injection (`=`, `+`, `-`, `@`) before CSV/Excel export.
