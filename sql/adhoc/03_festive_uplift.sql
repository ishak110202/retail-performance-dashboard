-- How much did each category gain in the 3 weeks around Diwali 2026, against the 6 weeks before?
WITH w AS (
    SELECT category, week_start, SUM(net_sales) AS net_sales FROM mart_weekly GROUP BY ALL
)
SELECT category,
       ROUND(AVG(net_sales) FILTER (WHERE week_start BETWEEN DATE '2026-10-26' AND DATE '2026-11-09')) AS festive_week_avg,
       ROUND(AVG(net_sales) FILTER (WHERE week_start BETWEEN DATE '2026-09-07' AND DATE '2026-10-12')) AS prior_week_avg,
       ROUND(festive_week_avg / prior_week_avg - 1, 3) AS uplift
FROM w GROUP BY category ORDER BY uplift DESC;
