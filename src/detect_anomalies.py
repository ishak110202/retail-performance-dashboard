"""Flag stockouts, overstock and outlier SKUs, then price each risk in rupees.

1. Stock rules: days of cover against the next delivery (stockout risk) and against 90 days (overstock).
2. Weekly outliers: units sold against an expectation built from the SKU's own trailing rate and the
   category's movement that week, so festive peaks and promotions are not flagged.
3. Profile outliers: Isolation Forest on discount, margin, returns and velocity over 13 weeks.
"""
import duckdb
import numpy as np
import pandas as pd
from scipy.stats import nbinom, norm
from sklearn.ensemble import IsolationForest
from config import (DB, PROCESSED, OVERSTOCK_DAYS, VELOCITY_DAYS, BASELINE_WEEKS, OUTLIER_Z,
                    RECENT_WEEKS, PROFILE_WEEKS, CONTAMINATION, SEED)

con = duckdb.connect(str(DB))
w = con.execute("SELECT * FROM mart_sku_weekly ORDER BY sku_id, territory_id, week_start").df()
KEY = ["sku_id", "territory_id"]
last_week = w.week_start.max()
as_of = w.snapshot_date.max()

# ---------- 2. weekly outliers
w["days_in"] = 7 - w.days_out_of_stock
w["rate"] = (w.units / w.days_in).where(w.days_in >= 5)       # units per in-stock day
own_mean = w.groupby(KEY).rate.transform("mean")
rel = w.rate / own_mean                                       # median ignores the odd shocked SKU
w["cat_index"] = rel.groupby([w.category, w.week_start]).transform("mean")
w["base"] = w.rate / w.cat_index
trail = w.groupby(KEY).base.transform(lambda s: s.shift().rolling(BASELINE_WEEKS, min_periods=5).median())
trail_mean = w.groupby(KEY).base.transform(lambda s: s.shift().rolling(BASELINE_WEEKS, min_periods=5).mean())
w["expected_units"] = (trail + trail_mean) / 2 * w.cat_index * w.days_in
ok = w.expected_units >= 3
# Gamma-Poisson tail probability: counts are Poisson and the baseline itself rests on only 8 weeks.
# The probability is reported as an equivalent z-score.
mu, u, k = w.expected_units.where(ok).to_numpy(), w.units.to_numpy(), BASELINE_WEEKS
p_low = nbinom.cdf(u, k * mu, k / (k + 1))
p_high = nbinom.sf(u - 1, k * mu, k / (k + 1))
w["z"] = np.where(u < mu, norm.ppf(p_low), norm.isf(p_high))
w["z"] = w.z.clip(-10, 10).where(ok)
w.loc[w.days_in < 5, "z"] = np.nan
out = w[w.z.abs() > OUTLIER_Z].copy()
out["direction"] = np.where(out.z > 0, "Spike", "Drop")
anomalies = out[["week_start", *KEY, "units", "expected_units", "z", "direction"]].round({"expected_units": 1, "z": 2})

# ---------- 3. profile outliers
prof = w[w.week_start > last_week - pd.Timedelta(weeks=PROFILE_WEEKS)]
g = prof.groupby(KEY + ["category"])
f = g[["units", "return_units", "gross_sales", "discount_amount", "net_sales", "gross_profit"]].sum().reset_index()
f["discount_rate"] = f.discount_amount / f.gross_sales
f["margin"] = f.gross_profit / f.net_sales
f["margin_gap"] = f.margin - f.groupby("category").margin.transform("median")
f["discount_gap"] = f.discount_rate - f.groupby("category").discount_rate.transform("median")
f["return_rate"] = f.return_units / f.units
X = f[["discount_gap", "margin_gap", "return_rate"]].fillna(0)
iso = IsolationForest(n_estimators=300, contamination=CONTAMINATION, random_state=SEED).fit(X)
f["profile_outlier"] = iso.predict(X) == -1

# ---------- 1. stock rules on the latest snapshot
r = w[w.week_start == last_week].copy()
recent = w[w.snapshot_date > as_of - pd.Timedelta(days=VELOCITY_DAYS)].groupby(KEY)[["units", "days_in"]].sum()
longer = prof.groupby(KEY)[["units", "days_in", "net_sales"]].sum()
recent_rate = (recent.units / recent.days_in.where(recent.days_in >= 7)).rename("r1")
long_rate = (longer.units / longer.days_in.where(longer.days_in > 0)).rename("r2")
price = (longer.net_sales / longer.units.where(longer.units > 0)).rename("net_price")
r = r.merge(pd.concat([recent_rate, long_rate, price], axis=1).reset_index(), on=KEY)
r["daily_units"] = r.r1.fillna(r.r2).fillna(0).clip(lower=0.02)
r["days_of_cover"] = r.on_hand_units / r.daily_units
to_eta = (pd.to_datetime(r.next_eta) - as_of).dt.days
overdue = (r.on_order_units > 0) & (to_eta <= 0)
# nothing on order, or an overdue order: assume a full lead time before stock lands
r["days_to_stock"] = np.where((r.on_order_units == 0) | overdue, r.lead_time_days, to_eta).astype(int)
r["order_overdue"] = overdue
r["gap_days"] = (r.days_to_stock - r.days_of_cover).clip(lower=0)
r["excess_units"] = (r.on_hand_units - OVERSTOCK_DAYS * r.daily_units).clip(lower=0)

r = r.merge(f[KEY + ["discount_rate", "margin", "profile_outlier"]], on=KEY)
rec = anomalies[anomalies.week_start > last_week - pd.Timedelta(weeks=RECENT_WEEKS)]
rec = rec.sort_values("week_start").groupby(KEY).direction.last().rename("recent_outlier").reset_index()
r = r.merge(rec, on=KEY, how="left")

stockout = r.on_hand_units == 0
risk = r.gap_days >= 1
over = (r.days_of_cover > OVERSTOCK_DAYS) & (r.excess_units >= 1)
outlier = r.recent_outlier.notna() | r.profile_outlier
r["status"] = np.select([stockout, risk, over, outlier],
                        ["Stockout", "Stockout risk", "Overstock", "Outlier"], "Healthy")
r["value_at_risk"] = np.select(
    [stockout, risk, over],
    [r.gap_days.clip(lower=1) * r.daily_units * r.net_price, r.gap_days * r.daily_units * r.net_price,
     r.excess_units * r.unit_cost], 0.0)
r["reason"] = np.select(
    [stockout & r.order_overdue, stockout, risk & r.order_overdue, risk, over,
     r.recent_outlier == "Spike", r.recent_outlier == "Drop", r.profile_outlier],
    ["Out of stock, delivery overdue", "Out of stock", "Low cover, delivery overdue", "Runs out before next delivery",
     f"More than {OVERSTOCK_DAYS} days of cover", "Demand spike in last 4 weeks", "Demand drop in last 4 weeks",
     "Unusual discount, margin or returns"], "")
risk_out = r[["snapshot_date", *KEY, "status", "reason", "value_at_risk", "on_hand_units", "on_order_units", "daily_units",
              "days_of_cover", "days_to_stock", "lead_time_days", "inventory_value", "discount_rate", "margin"]].copy()
risk_out["days_of_cover"] = risk_out.days_of_cover.clip(upper=999)
risk_out = risk_out.round({"value_at_risk": 0, "daily_units": 2, "days_of_cover": 1, "inventory_value": 2,
                           "discount_rate": 4, "margin": 4})

for name, d in (("sku_risk", risk_out), ("sku_anomalies", anomalies)):
    con.register("tmp", d)
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM tmp")
    d.to_csv(PROCESSED / f"{name}.csv", index=False, date_format="%Y-%m-%d")
con.close()
print(risk_out.groupby("status").agg(skus=("sku_id", "size"), value=("value_at_risk", "sum")).to_string())
print("weekly outliers:", anomalies.direction.value_counts().to_dict())
