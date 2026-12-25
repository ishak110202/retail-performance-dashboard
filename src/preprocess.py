"""Clean the raw sales extract with pandas and log what was changed."""
import pandas as pd
from config import RAW, PROCESSED, START, END

raw = pd.read_csv(RAW / "sales_lines.csv", dtype={"order_date": str})
products = pd.read_csv(RAW / "products.csv")
stores = pd.read_csv(RAW / "stores.csv")
log = [("Raw rows read", len(raw))]
df = raw.copy()

n = len(df)
df = df[~df.line_id.str.startswith("TEST")]
log.append(("Test rows removed", n - len(df)))

n = len(df)
df = df.drop_duplicates("line_id")
log.append(("Duplicate lines removed", n - len(df)))

dmy = df.order_date.str.contains("/")
df["order_date"] = pd.to_datetime(df.order_date.where(~dmy), format="%Y-%m-%d").fillna(
    pd.to_datetime(df.order_date.where(dmy), format="%d/%m/%Y"))
log.append(("Dates converted from DD/MM/YYYY", int(dmy.sum())))

fixed = df.store_id.str.strip().str.upper()
log.append(("Store codes standardised", int((fixed != df.store_id).sum())))
df["store_id"] = fixed

price = df.sku_id.map(products.set_index("sku_id").list_price)
log.append(("Missing prices filled from product master", int(df.unit_price.isna().sum())))
df["unit_price"] = df.unit_price.fillna(price)

pct = df.discount_pct > 1
log.append(("Discounts rescaled from percent to fraction", int(pct.sum())))
df.loc[pct, "discount_pct"] = df.discount_pct / 100
df["discount_pct"] = df.discount_pct.round(2)

bad = (~df.store_id.isin(stores.store_id) | ~df.sku_id.isin(products.sku_id) | (df.quantity <= 0)
       | ~df.order_date.between(START, END) | ~df.discount_pct.between(0, 1))
log.append(("Unfixable rows rejected", int(bad.sum())))
df = df[~bad].sort_values("line_id")
log.append(("Clean rows loaded", len(df)))

df.to_csv(PROCESSED / "sales_clean.csv", index=False, date_format="%Y-%m-%d")
pd.DataFrame(log, columns=["step", "rows"]).to_csv(PROCESSED / "data_quality_log.csv", index=False)
for k, v in log:
    print(f"  {k:<45}{v:>9,}")
