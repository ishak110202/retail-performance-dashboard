-- Where could excess stock in one territory cover a stockout of the same SKU in another?
SELECT p.sku_name, short.territory_id AS short_in, long.territory_id AS excess_in, short.status,
       ROUND(short.daily_units * short.days_to_stock) AS units_needed,
       ROUND(long.on_hand_units - 90 * long.daily_units) AS units_available
FROM sku_risk short
JOIN sku_risk long ON long.sku_id = short.sku_id AND long.status = 'Overstock'
JOIN dim_product p ON p.sku_id = short.sku_id
WHERE short.status IN ('Stockout', 'Stockout risk')
ORDER BY units_needed DESC;
