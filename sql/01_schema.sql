-- Star schema: 4 dimensions, 3 facts.
CREATE OR REPLACE TABLE dim_territory (territory_id VARCHAR PRIMARY KEY, territory_name VARCHAR NOT NULL);
CREATE OR REPLACE TABLE dim_store (
    store_id VARCHAR PRIMARY KEY, store_name VARCHAR NOT NULL, city VARCHAR, format VARCHAR,
    territory_id VARCHAR NOT NULL, territory_name VARCHAR NOT NULL);
CREATE OR REPLACE TABLE dim_product (
    sku_id VARCHAR PRIMARY KEY, sku_name VARCHAR NOT NULL, category VARCHAR NOT NULL, item_type VARCHAR,
    list_price DECIMAL(10,2) NOT NULL, unit_cost DECIMAL(10,2) NOT NULL, lead_time_days INTEGER NOT NULL);
CREATE OR REPLACE TABLE dim_date (
    date DATE PRIMARY KEY, week_start DATE NOT NULL, month_start DATE NOT NULL,
    month_label VARCHAR, quarter_label VARCHAR, year INTEGER);
CREATE OR REPLACE TABLE fact_sales (
    line_id VARCHAR PRIMARY KEY, order_date DATE NOT NULL, store_id VARCHAR NOT NULL, territory_id VARCHAR NOT NULL,
    sku_id VARCHAR NOT NULL, line_type VARCHAR NOT NULL, units INTEGER, return_units INTEGER,
    gross_sales DECIMAL(14,2), discount_amount DECIMAL(14,2), returns_amount DECIMAL(14,2),
    net_sales DECIMAL(14,2), cogs DECIMAL(14,2), gross_profit DECIMAL(14,2));
CREATE OR REPLACE TABLE fact_inventory (
    snapshot_date DATE NOT NULL, sku_id VARCHAR NOT NULL, territory_id VARCHAR NOT NULL,
    on_hand_units INTEGER, received_units INTEGER, on_order_units INTEGER, next_eta DATE,
    days_out_of_stock INTEGER, inventory_value DECIMAL(14,2),
    PRIMARY KEY (snapshot_date, sku_id, territory_id));
CREATE OR REPLACE TABLE fact_target (
    week_start DATE NOT NULL, store_id VARCHAR NOT NULL, territory_id VARCHAR NOT NULL,
    target_net_sales DECIMAL(14,2), PRIMARY KEY (week_start, store_id));
