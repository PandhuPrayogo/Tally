# Standard Operating Procedure: Monthly Tally Reporting Refresh

Owner: Data Analyst Intern  
Cadence: Monthly (first business day of each month)  
Systems: Python (`clean_data.py`, `audit_checks.py`, `load_sqlite.py`), PostgreSQL, Metabase, Google Sheets

## 1. Ingest and Clean Monthly Export
1. Place the latest monthly CSV export into `data/raw_retail_orders.csv`.
2. Run the cleaning pipeline:
   ```powershell
   python clean_data.py data/raw_retail_orders.csv
   ```
3. Inspect `data/cleaning_receipt.json` and review `data/quarantine_rows.csv` for operational data-entry defects (negative quantities or invalid ship dates).

## 2. Run Automated Governance Audit
1. Execute the audit gate before publishing any numbers:
   ```powershell
   python audit_checks.py
   ```
2. Stop the release if `audit_checks.py` exits non-zero. Escalate unresolved anomalies in `quarantine_rows.csv` to the Operations Lead.

## 3. Refresh Databases and Metabase Dashboard
1. Rebuild the local SQLite mirror and regenerate `DATA_DICTIONARY.md`:
   ```powershell
   python load_sqlite.py
   ```
2. Start or refresh PostgreSQL and Metabase locally:
   ```powershell
   docker compose up -d
   ```
3. In Metabase (`http://localhost:3000`), connect using the read-only role `retail_ro` and refresh the 5 saved questions from `sql/queries.sql`.

## 4. Reconcile Spreadsheets and Deliver Monthly Briefing
1. Upload `data/tally_sheets_ready.xlsx` to Google Sheets.
2. Confirm that `kpi_summary` totals in Google Sheets match Query 5 in `sql/queries.sql` (`total_sales` and `total_profit` variance `< 0.01`).
3. Flag any category whose monthly Gross Margin % drops more than 5 percentage points month-over-month (for example, November Furniture promotions) in the monthly stakeholder deck.
