"""Export the marts to docs/data.js, the only data file the web dashboard (docs/index.html) reads."""
import json
import duckdb
import pandas as pd
from config import DB, PROCESSED, ROOT

con = duckdb.connect(str(DB), read_only=True)
rows = lambda q: [list(r) for r in con.execute(q).fetchall()]
data = {
    "weeks": [str(r[0]) for r in rows("SELECT DISTINCT week_start FROM mart_weekly ORDER BY 1")],
    # week, territory, category, gross, discount, net, cogs, profit, inventory value, out-of-stock days, SKU days, units
    "weekly": rows("""SELECT week_start::VARCHAR, territory, category, ROUND(gross_sales)::INT, ROUND(discount_amount)::INT,
        ROUND(net_sales)::INT, ROUND(cogs)::INT, ROUND(gross_profit)::INT, ROUND(inventory_value)::INT,
        out_of_stock_days::INT, sku_days::INT, units::INT FROM mart_weekly ORDER BY 1, 2, 3"""),
    # week, store, territory, format, net, target
    "stores": rows("""SELECT week_start::VARCHAR, store_name, territory, format, ROUND(net_sales)::INT,
        ROUND(target_net_sales)::INT FROM mart_store_weekly ORDER BY 1, 3, 2"""),
    # id, SKU, category, territory, status, reason, value at risk, on hand, on order, daily units, cover, days to stock, discount, margin
    "risk": rows("""SELECT r.sku_id || '-' || r.territory_id, p.sku_name, p.category, t.territory_name, r.status, r.reason,
        r.value_at_risk::INT, r.on_hand_units::INT, r.on_order_units::INT, r.daily_units, r.days_of_cover, r.days_to_stock::INT,
        r.discount_rate, r.margin FROM sku_risk r JOIN dim_product p USING (sku_id) JOIN dim_territory t USING (territory_id)
        ORDER BY r.value_at_risk DESC, 1"""),
    "history": {}, "outliers": {},
    "scorecard": pd.read_csv(PROCESSED / "detection_scorecard.csv")[["check", "planted", "found"]].values.tolist(),
    "lines": con.execute("SELECT COUNT(*) FROM fact_sales").fetchone()[0],
}
for sid, u, h in rows("""SELECT w.sku_id || '-' || w.territory_id, LIST(w.units ORDER BY w.week_start), LIST(w.on_hand_units ORDER BY w.week_start)
        FROM mart_sku_weekly w JOIN sku_risk r USING (sku_id, territory_id) WHERE r.status <> 'Healthy' GROUP BY 1 ORDER BY 1"""):
    data["history"][sid] = [[int(x) for x in u], [int(x) for x in h]]
for sid, wk, exp, d in rows("""SELECT sku_id || '-' || territory_id, STRFTIME(week_start, '%Y-%m-%d'), expected_units, direction
        FROM sku_anomalies ORDER BY 1, 2"""):
    if sid in data["history"]:
        data["outliers"].setdefault(sid, []).append([wk, exp, d])
con.close()
out = ROOT / "docs" / "data.js"
out.write_text("window.DATA=" + json.dumps(data, separators=(",", ":"), ensure_ascii=False) + ";\n", encoding="utf-8")
print(f"saved docs/data.js ({out.stat().st_size / 1024:.0f} KB)")
