-- Tally SQL Reference Library (PostgreSQL / Metabase)
-- All queries are read-only SELECT statements for recurring monthly reporting.

-- 1. Monthly Revenue, Profit, and Gross Margin Trend
-- Metabase variable: replace '2026-01-01' with {{start_month}} if filtering dynamically.
SELECT
    DATE_TRUNC('month', order_date)::DATE AS report_month,
    COUNT(*) AS order_count,
    ROUND(SUM(sales), 2) AS total_sales,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(100.0 * SUM(profit) / NULLIF(SUM(sales), 0), 2) AS gross_margin_pct
FROM retail_orders
WHERE order_date >= '2026-01-01'
GROUP BY 1
ORDER BY 1;

-- 2. Monthly Category Margin & Discount Impact (Isolates November Furniture Margin Drop)
SELECT
    DATE_TRUNC('month', order_date)::DATE AS report_month,
    category,
    COUNT(*) AS order_count,
    ROUND(SUM(sales), 2) AS total_sales,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(100.0 * AVG(discount), 2) AS avg_discount_pct,
    ROUND(100.0 * SUM(profit) / NULLIF(SUM(sales), 0), 2) AS gross_margin_pct
FROM retail_orders
GROUP BY 1, 2
ORDER BY 1 DESC, gross_margin_pct ASC;

-- 3. Repeat Customer Rate & Revenue Share by Region
WITH customer_orders AS (
    SELECT
        region,
        customer_id,
        COUNT(*) AS orders_per_customer,
        SUM(sales) AS customer_sales
    FROM retail_orders
    GROUP BY region, customer_id
)
SELECT
    region,
    COUNT(*) AS unique_customers,
    COUNT(*) FILTER (WHERE orders_per_customer >= 2) AS repeat_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE orders_per_customer >= 2) / NULLIF(COUNT(*), 0), 2) AS repeat_rate_pct,
    ROUND(SUM(customer_sales), 2) AS total_sales
FROM customer_orders
GROUP BY region
ORDER BY total_sales DESC;

-- 4. Shipping SLA Compliance (Late Delivery Threshold: > 3 Days)
SELECT
    region,
    COUNT(*) AS total_orders,
    COUNT(*) FILTER (WHERE shipping_days > 3) AS late_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE shipping_days <= 3) / NULLIF(COUNT(*), 0), 2) AS sla_on_time_pct,
    ROUND(AVG(shipping_days), 2) AS avg_shipping_days
FROM retail_orders
GROUP BY region
ORDER BY sla_on_time_pct ASC;

-- 5. Executive Reconciliation Check (Must Match cleaning_receipt.json & Google Sheets)
SELECT
    COUNT(*) AS clean_rows,
    ROUND(SUM(sales), 2) AS total_sales,
    ROUND(SUM(profit), 2) AS total_profit,
    ROUND(100.0 * SUM(profit) / NULLIF(SUM(sales), 0), 2) AS overall_margin_pct
FROM retail_orders;
