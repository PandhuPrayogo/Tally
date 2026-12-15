CREATE TABLE IF NOT EXISTS retail_orders (
    order_id TEXT NOT NULL,
    order_date DATE NOT NULL,
    ship_date DATE NOT NULL,
    customer_id TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    region TEXT NOT NULL,
    sku_id TEXT NOT NULL,
    category TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price > 0),
    unit_cost NUMERIC(10, 2) NOT NULL CHECK (unit_cost > 0),
    discount NUMERIC(4, 2) NOT NULL CHECK (discount >= 0 AND discount <= 0.8),
    sales NUMERIC(12, 2) NOT NULL,
    profit NUMERIC(12, 2) NOT NULL,
    shipping_days INTEGER NOT NULL CHECK (shipping_days >= 0),
    PRIMARY KEY (order_id, sku_id),
    CHECK (ship_date >= order_date)
);

COPY retail_orders
FROM '/data/cleaned_retail_orders.csv'
WITH (FORMAT csv, HEADER true);

CREATE INDEX IF NOT EXISTS idx_retail_orders_date ON retail_orders (order_date);
CREATE INDEX IF NOT EXISTS idx_retail_orders_category ON retail_orders (category);

-- Dedicated read-only role for Metabase and downstream BI/AI queries.
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'retail_ro') THEN
        CREATE ROLE retail_ro LOGIN PASSWORD 'local_ro_only';
    END IF;
END $$;

REVOKE ALL ON SCHEMA public FROM retail_ro;
GRANT USAGE ON SCHEMA public TO retail_ro;
GRANT SELECT ON TABLE retail_orders TO retail_ro;
