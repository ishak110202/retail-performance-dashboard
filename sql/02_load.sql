-- Load the cleaned files. ${RAW} and ${PROCESSED} are filled in by src/build_warehouse.py.
INSERT INTO dim_territory SELECT * FROM read_csv('${RAW}/territories.csv', header = true);

INSERT INTO dim_store
SELECT s.store_id, s.store_name, s.city, s.format, s.territory_id, t.territory_name
FROM read_csv('${RAW}/stores.csv', header = true) s JOIN dim_territory t USING (territory_id);

INSERT INTO dim_product
SELECT sku_id, sku_name, category, item_type, list_price, unit_cost, lead_time_days
FROM read_csv('${RAW}/products.csv', header = true);

INSERT INTO dim_date
SELECT d::DATE, date_trunc('week', d)::DATE, date_trunc('month', d)::DATE, strftime(d, '%b %Y'),
       'Q' || quarter(d) || ' ' || year(d), year(d)
FROM generate_series(TIMESTAMP '${START}', TIMESTAMP '${END}', INTERVAL 1 DAY) g(d);

-- Returns reduce net sales. Returned goods are written off, so their cost is not recovered.
INSERT INTO fact_sales
WITH priced AS (
    SELECT c.*, s.territory_id, (c.line_type = 'RETURN') AS is_return,
           c.quantity * c.unit_price AS list_value,
           ROUND(c.quantity * c.unit_price * c.discount_pct, 2) AS disc_value,
           c.quantity * p.unit_cost AS cost_value
    FROM read_csv('${PROCESSED}/sales_clean.csv', header = true) c
    JOIN dim_store s USING (store_id) JOIN dim_product p USING (sku_id)
), amounts AS (
    SELECT line_id, order_date, store_id, territory_id, sku_id, line_type,
           CASE WHEN is_return THEN 0 ELSE quantity END AS units,
           CASE WHEN is_return THEN quantity ELSE 0 END AS return_units,
           CASE WHEN is_return THEN 0 ELSE list_value END AS gross_sales,
           CASE WHEN is_return THEN 0 ELSE disc_value END AS discount_amount,
           CASE WHEN is_return THEN list_value - disc_value ELSE 0 END AS returns_amount,
           CASE WHEN is_return THEN 0 ELSE cost_value END AS cogs
    FROM priced
)
SELECT line_id, order_date, store_id, territory_id, sku_id, line_type, units, return_units,
       gross_sales, discount_amount, returns_amount,
       gross_sales - discount_amount - returns_amount AS net_sales, cogs,
       gross_sales - discount_amount - returns_amount - cogs AS gross_profit
FROM amounts;

INSERT INTO fact_inventory
SELECT i.snapshot_date, i.sku_id, i.territory_id, i.on_hand_units, i.received_units, i.on_order_units,
       i.next_eta, i.days_out_of_stock, i.on_hand_units * p.unit_cost
FROM read_csv('${RAW}/inventory_snapshots.csv', header = true) i JOIN dim_product p USING (sku_id);

INSERT INTO fact_target
SELECT t.week_start, t.store_id, s.territory_id, t.target_net_sales
FROM read_csv('${RAW}/store_targets.csv', header = true) t JOIN dim_store s USING (store_id);
