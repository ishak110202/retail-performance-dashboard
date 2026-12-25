-- Which SKUs carry the most value at risk right now, and why?
SELECT p.sku_name, t.territory_name, r.status, r.reason, r.days_of_cover, r.days_to_stock, r.value_at_risk
FROM sku_risk r JOIN dim_product p USING (sku_id) JOIN dim_territory t USING (territory_id)
WHERE r.status <> 'Healthy'
ORDER BY r.value_at_risk DESC
LIMIT 20;
