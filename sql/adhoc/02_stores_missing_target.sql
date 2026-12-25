-- Which stores missed 95% of target in at least 3 of the last 4 weeks?
WITH recent AS (
    SELECT *, net_sales / target_net_sales AS attainment
    FROM mart_store_weekly
    WHERE week_start > (SELECT MAX(week_start) FROM mart_store_weekly) - INTERVAL 28 DAY
)
SELECT store_name, territory, COUNT(*) FILTER (WHERE attainment < 0.95) AS weeks_missed,
       ROUND(SUM(net_sales) / SUM(target_net_sales), 3) AS attainment_4w,
       ROUND(SUM(net_sales - target_net_sales)) AS variance_4w
FROM recent
GROUP BY ALL
HAVING COUNT(*) FILTER (WHERE attainment < 0.95) >= 3
ORDER BY variance_4w;
