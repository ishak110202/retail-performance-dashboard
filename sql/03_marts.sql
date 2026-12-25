-- Reporting views read by anomaly detection, the Excel report and the web dashboard.
CREATE OR REPLACE VIEW mart_weekly AS          -- week x territory x category
WITH s AS (
    SELECT d.week_start, f.territory_id, p.category, SUM(units) units, SUM(gross_sales) gross_sales,
           SUM(discount_amount) discount_amount, SUM(returns_amount) returns_amount,
           SUM(net_sales) net_sales, SUM(cogs) cogs, SUM(gross_profit) gross_profit
    FROM fact_sales f JOIN dim_date d ON d.date = f.order_date JOIN dim_product p USING (sku_id)
    GROUP BY ALL
), i AS (
    SELECT d.week_start, f.territory_id, p.category, SUM(inventory_value) inventory_value,
           SUM(days_out_of_stock) out_of_stock_days, COUNT(*) * 7 AS sku_days
    FROM fact_inventory f JOIN dim_date d ON d.date = f.snapshot_date JOIN dim_product p USING (sku_id)
    GROUP BY ALL
)
SELECT i.week_start, t.territory_name AS territory, i.category,
       COALESCE(units, 0) units, COALESCE(gross_sales, 0) gross_sales, COALESCE(discount_amount, 0) discount_amount,
       COALESCE(returns_amount, 0) returns_amount, COALESCE(net_sales, 0) net_sales, COALESCE(cogs, 0) cogs,
       COALESCE(gross_profit, 0) gross_profit, inventory_value, out_of_stock_days, sku_days
FROM i LEFT JOIN s USING (week_start, territory_id, category) JOIN dim_territory t USING (territory_id);

CREATE OR REPLACE VIEW mart_store_weekly AS    -- week x store, with target
WITH s AS (
    SELECT d.week_start, f.store_id, SUM(net_sales) net_sales, SUM(gross_profit) gross_profit
    FROM fact_sales f JOIN dim_date d ON d.date = f.order_date GROUP BY ALL
)
SELECT t.week_start, st.store_id, st.store_name, st.territory_name AS territory, st.format,
       COALESCE(s.net_sales, 0) net_sales, COALESCE(s.gross_profit, 0) gross_profit, t.target_net_sales
FROM fact_target t JOIN dim_store st USING (store_id) LEFT JOIN s USING (week_start, store_id);

CREATE OR REPLACE VIEW mart_sku_weekly AS      -- week x SKU x territory
WITH s AS (
    SELECT d.week_start, f.sku_id, f.territory_id, SUM(units) units, SUM(return_units) return_units,
           SUM(gross_sales) gross_sales, SUM(discount_amount) discount_amount,
           SUM(net_sales) net_sales, SUM(cogs) cogs, SUM(gross_profit) gross_profit
    FROM fact_sales f JOIN dim_date d ON d.date = f.order_date GROUP BY ALL
)
SELECT d.week_start, i.snapshot_date, i.sku_id, i.territory_id, p.category, p.lead_time_days, p.unit_cost,
       COALESCE(units, 0)::INTEGER units, COALESCE(return_units, 0)::INTEGER return_units,
       COALESCE(gross_sales, 0)::DOUBLE gross_sales, COALESCE(discount_amount, 0)::DOUBLE discount_amount,
       COALESCE(net_sales, 0)::DOUBLE net_sales, COALESCE(cogs, 0)::DOUBLE cogs,
       COALESCE(gross_profit, 0)::DOUBLE gross_profit,
       i.on_hand_units, i.received_units, i.on_order_units, i.next_eta, i.days_out_of_stock,
       i.inventory_value::DOUBLE inventory_value
FROM fact_inventory i JOIN dim_date d ON d.date = i.snapshot_date JOIN dim_product p USING (sku_id)
LEFT JOIN s ON s.week_start = d.week_start AND s.sku_id = i.sku_id AND s.territory_id = i.territory_id;
