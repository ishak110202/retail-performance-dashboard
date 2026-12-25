"""Reconcile the pipeline end to end. Exits with an error if any check fails."""
import sys
import duckdb
import pandas as pd
from config import DB, RAW

con = duckdb.connect(str(DB), read_only=True)
one = lambda q: con.execute(q).fetchone()[0]
res = []


def check(name, ok):
    res.append(ok)
    print(f"  {'PASS' if ok else 'FAIL'}  {name}")


raw = pd.read_csv(RAW / "sales_lines.csv")
raw = raw[~raw.line_id.str.startswith("TEST")].drop_duplicates("line_id")
check("Every valid raw line is in fact_sales", len(raw) == one("SELECT COUNT(*) FROM fact_sales"))
check("Quantities match the raw extract", raw.quantity.sum() == one("SELECT SUM(units + return_units) FROM fact_sales"))
check("Net sales = gross - discounts - returns", abs(one("SELECT SUM(net_sales - (gross_sales - discount_amount - returns_amount)) FROM fact_sales")) < 0.01)
check("Weekly mart net sales = fact_sales", abs(one("SELECT (SELECT SUM(net_sales) FROM mart_weekly) - (SELECT SUM(net_sales) FROM fact_sales)")) < 0.01)
check("Store mart net sales = fact_sales", abs(one("SELECT (SELECT SUM(net_sales) FROM mart_store_weekly) - (SELECT SUM(net_sales) FROM fact_sales)")) < 0.01)
check("Stock balances: opening + received - sold = closing", one("""
    SELECT COUNT(*) FROM (SELECT on_hand_units, received_units, units,
        LAG(on_hand_units) OVER (PARTITION BY sku_id, territory_id ORDER BY week_start) AS opening FROM mart_sku_weekly)
    WHERE opening IS NOT NULL AND opening + received_units - units <> on_hand_units""") == 0)
check("One risk row per SKU and territory", one("SELECT COUNT(*) = COUNT(DISTINCT sku_id || territory_id) AND COUNT(*) = (SELECT COUNT(*) FROM dim_product) * (SELECT COUNT(*) FROM dim_territory) FROM sku_risk"))
check("Every zero-stock SKU is flagged Stockout", one("SELECT COUNT(*) FROM sku_risk WHERE (on_hand_units = 0) <> (status = 'Stockout')") == 0)
con.close()
sys.exit(0 if all(res) else 1)
