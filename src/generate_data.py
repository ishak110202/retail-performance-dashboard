"""Create the synthetic raw extracts: sales lines, inventory snapshots, master data, targets.

Everything here is simulated. Demand, replenishment and lost sales are played out day by day,
so sales and stock agree with each other. Known problems (supply gaps, over-buys, demand
shocks, margin leaks) are planted and logged in data/truth/ so detection can be scored.
"""
import numpy as np
import pandas as pd
from config import RAW, TRUTH, SEED, START, END

rng = np.random.default_rng(SEED)

TERRITORIES = [("T01", "North", 1.15), ("T02", "South", 1.25), ("T03", "East", 0.75),
               ("T04", "West", 1.10), ("T05", "Central", 0.75)]
CITIES = {"T01": ["Delhi", "Gurugram", "Noida", "Chandigarh", "Jaipur", "Lucknow"],
          "T02": ["Bengaluru", "Chennai", "Hyderabad", "Kochi", "Mysuru", "Coimbatore"],
          "T03": ["Kolkata", "Dhanbad", "Ranchi", "Patna", "Bhubaneswar"],
          "T04": ["Mumbai", "Pune", "Ahmedabad", "Surat", "Nashik", "Vadodara"],
          "T05": ["Bhopal", "Indore", "Nagpur", "Raipur", "Jabalpur"]}
CATEGORIES = {  # price range, cost share of list price, item types
    "Skincare": ((349, 1499), 0.42, ["Face Serum", "Moisturiser", "Sunscreen", "Face Wash", "Night Cream"]),
    "Haircare": ((249, 899), 0.48, ["Shampoo", "Conditioner", "Hair Oil", "Hair Mask", "Hair Serum"]),
    "Fragrance": ((599, 2999), 0.38, ["Eau de Parfum", "Body Mist", "Eau de Toilette", "Roll-On", "Gift Set"]),
    "Makeup": ((299, 1299), 0.40, ["Lipstick", "Foundation", "Kajal", "Mascara", "Blush"]),
    "Bath & Body": ((199, 799), 0.50, ["Body Lotion", "Shower Gel", "Body Scrub", "Hand Cream", "Bath Salts"]),
    "Personal Care": ((149, 499), 0.55, ["Deodorant", "Face Wipes", "Lip Balm", "Talc", "Hand Wash"]),
}
VARIANTS = ["Rose", "Vanilla", "Citrus", "Aloe"]

# ---------- master data
products = []
for cat, ((lo, hi), cost_share, items) in CATEGORIES.items():
    for item in items:
        base = rng.uniform(lo, hi)
        for v in VARIANTS:
            price = round(base * rng.uniform(0.92, 1.08) / 10) * 10 - 1
            products.append((f"SKU{len(products)+1:04d}", f"{v} {item}", cat, item, price,
                             round(price * cost_share * rng.uniform(0.93, 1.07), 2),
                             int(rng.choice([7, 10, 14, 21, 28], p=[.2, .25, .3, .15, .1]))))
products = pd.DataFrame(products, columns=["sku_id", "sku_name", "category", "item_type",
                                           "list_price", "unit_cost", "lead_time_days"])
stores = []
for tid, _, _ in TERRITORIES:
    for i in range(8):
        city = CITIES[tid][i % len(CITIES[tid])]
        stores.append((f"ST{len(stores)+1:03d}", tid, city, rng.choice(["Mall", "High Street", "Airport"], p=[.5, .4, .1]),
                       rng.lognormal(0, .35)))
stores = pd.DataFrame(stores, columns=["store_id", "territory_id", "city", "format", "size"])
stores["store_name"] = stores.city + " " + (stores.groupby("city").cumcount() + 1).astype(str)

# ---------- demand by SKU x territory x day
dates = pd.date_range(START, END)
D, P, T = len(dates), len(products), len(TERRITORIES)
N = P * T
sku_ix, ter_ix = np.repeat(np.arange(P), T), np.tile(np.arange(T), P)
cats = products.category.to_numpy()[sku_ix]
lead = products.lead_time_days.to_numpy()[sku_ix]
pop = rng.lognormal(0, .55, P)
base = 0.47 * pop[sku_ix] * np.array([t[2] for t in TERRITORIES])[ter_ix] * rng.lognormal(0, .2, N)
dow = np.array([.85, .85, .9, .95, 1.1, 1.25, 1.1])[dates.dayofweek]


def bump(centre, width, height):
    return height * np.exp(-((dates - pd.Timestamp(centre)).days.to_numpy() / width) ** 2)


season = 1 + 0.12 * np.arange(D) / D
season = season * (1 + bump("2025-10-16", 12, .9) + bump("2026-11-03", 12, .9) + bump("2025-12-24", 8, .35)
                   + bump("2026-02-10", 6, .25) + bump("2026-12-24", 8, .35))
doy = dates.dayofyear.to_numpy()
summer = np.exp(-(((doy - 130) / 45) ** 2))
winter = np.exp(-((np.minimum(np.abs(doy - 5), 365 - np.abs(doy - 5)) / 45) ** 2))
cat_season = {"Skincare": 1 + .25 * summer + .15 * winter, "Haircare": 1 + .1 * summer,
              "Fragrance": 1 + .15 * winter, "Makeup": np.ones(D),
              "Bath & Body": 1 + .35 * winter, "Personal Care": 1 + .3 * summer}
# two-week category promotions
promo = {c: np.zeros(D) for c in CATEGORIES}
for c in CATEGORIES:
    for s in rng.choice(np.arange(3, 75), 5, replace=False):
        promo[c][s * 7:(s + 2) * 7] = 0.15

demand = np.empty((N, D))
for c in CATEGORIES:
    m = cats == c
    demand[m] = base[m, None] * dow * season * cat_season[c] * (1 + 2.2 * promo[c])
expected = demand.copy()

# ---------- planted problems
events = []
extra_disc = np.zeros((N, D))
blocked = np.zeros((N, D), bool)
overbuy = {}
free = list(rng.permutation(np.where(base > .36)[0]))
for k in range(34):                                   # supply gaps: 14 are still open at the end
    i = free.pop()
    s = rng.integers(D - 75, D - 24) if k < 14 else rng.integers(60, D - 120)
    e = D if k < 14 else s + rng.integers(60, 95)
    blocked[i, s:e] = True
    events.append((i, "supply_gap", s, min(e, D) - 1))
for k in range(18):                                   # over-buys in the last 5 months
    i, s = free.pop(), rng.integers(D - 150, D - 50)
    overbuy[i] = (s, rng.uniform(3, 5))
    events.append((i, "over_buy", s, D - 1))
for k in range(90):                                   # one-week demand shocks
    i, w = free.pop(), rng.integers(12, 77)
    if k < 12:
        w = rng.integers(74, 77)
    up = k % 3 != 0
    demand[i, w * 7:(w + 1) * 7] *= rng.uniform(3, 4.5) if up else rng.uniform(0, .1)
    events.append((i, "demand_spike" if up else "demand_drop", w * 7, w * 7 + 6))
for k in range(10):                                   # margin leaks in the last quarter
    i = free.pop()
    extra_disc[i, D - 91:] = rng.uniform(.28, .40)
    events.append((i, "margin_leak", D - 91, D - 1))

# ---------- play it out day by day
stock = np.round(base * (lead + 30) * 1.05).astype(int) + 3
sold = np.zeros((N, D), int)
close = np.zeros((N, D), int)
recv = np.zeros((N, D), int)
pipe = [[] for _ in range(N)]                         # open orders: [eta, qty]
on_order = np.zeros((N, D), int)
eta = np.full((N, D), -1)
draw = rng.poisson(demand)
for d in range(D):
    for i in range(N):
        if pipe[i] and not blocked[i, d]:
            due = [o for o in pipe[i] if o[0] <= d]
            if due:
                q = sum(o[1] for o in due)
                stock[i] += q
                recv[i, d] = q
                pipe[i] = [o for o in pipe[i] if o[0] > d]
    sold[:, d] = np.minimum(draw[:, d], stock)
    stock -= sold[:, d]
    close[:, d] = stock
    if d % 7 == 6:                                    # weekly replenishment review
        # planners forecast from the seasonal plan, with error
        for i in range(N):
            horizon = expected[i, d + 1:d + 1 + lead[i] + 30]
            plan = horizon.sum() if len(horizon) == lead[i] + 30 else expected[i, -28:].mean() * (lead[i] + 30)
            target = plan * rng.normal(1, .08) + 1.8 * np.sqrt(plan) + 1
            need = target - stock[i] - sum(o[1] for o in pipe[i])
            if i in overbuy and d >= overbuy[i][0]:
                need = max(need, target) * overbuy[i][1]
                del overbuy[i]
            if need >= 4:
                pipe[i].append([d + int(lead[i]) + int(rng.integers(-1, 3)), int(np.ceil(need))])
    on_order[:, d] = [sum(o[1] for o in p) for p in pipe]
    eta[:, d] = [min((o[0] for o in p), default=-1) for p in pipe]

# ---------- split units into order lines
line_i, line_d, line_q = [], [], []
for i, d in zip(*np.nonzero(sold)):
    left = sold[i, d]
    while left > 0:
        q = min(left, 1 + rng.poisson(2.1))
        line_i.append(i); line_d.append(d); line_q.append(q)
        left -= q
li, ld, lq = map(np.array, (line_i, line_d, line_q))
store_pick = np.empty(len(li), object)
for t in range(T):
    m = ter_ix[li] == t
    s = stores[stores.territory_id == TERRITORIES[t][0]]
    store_pick[m] = rng.choice(s.store_id, m.sum(), p=s["size"] / s["size"].sum())
base_disc = np.array([promo[c][d] for c, d in zip(cats[li], ld)])
disc = np.where(rng.random(len(li)) < .25, rng.choice([.05, .10], len(li)), 0)
disc = np.round(np.clip(np.maximum(base_disc, disc) + extra_disc[li, ld], 0, .6), 2)
sales = pd.DataFrame({"order_date": dates[ld], "store_id": store_pick, "sku_id": products.sku_id.to_numpy()[sku_ix[li]],
                      "line_type": "SALE", "quantity": lq, "unit_price": products.list_price.to_numpy()[sku_ix[li]],
                      "discount_pct": disc})
ret = sales[rng.random(len(sales)) < .022].copy()     # customer returns, written off rather than restocked
ret["order_date"] = np.minimum(ret.order_date + pd.to_timedelta(rng.integers(1, 12, len(ret)), "D"), dates[-1])
ret["line_type"] = "RETURN"
sales = pd.concat([sales, ret]).sort_values("order_date", kind="stable").reset_index(drop=True)
sales.insert(0, "line_id", [f"L{n:07d}" for n in range(1, len(sales) + 1)])
clean_n = len(sales)

# ---------- make the extract as messy as a real one
raw = sales.copy()
raw["order_date"] = raw.order_date.dt.strftime("%Y-%m-%d")
m = rng.random(len(raw)) < .06
raw.loc[m, "order_date"] = pd.to_datetime(raw.loc[m, "order_date"]).dt.strftime("%d/%m/%Y")
m = rng.random(len(raw)) < .03
raw.loc[m, "store_id"] = " " + raw.loc[m, "store_id"].str.lower()
raw["unit_price"] = raw.unit_price.astype(float)
raw.loc[rng.random(len(raw)) < .012, "unit_price"] = np.nan
raw.loc[rng.random(len(raw)) < .01, "discount_pct"] *= 100    # typed as 15 instead of 0.15
dup = raw.sample(frac=.013, random_state=SEED)
test = raw.sample(150, random_state=1).assign(quantity=999, line_id=[f"TEST{n:04d}" for n in range(150)])
raw = pd.concat([raw, dup, test]).sample(frac=1, random_state=SEED)
raw.to_csv(RAW / "sales_lines.csv", index=False)

# ---------- weekly inventory snapshots, taken at Sunday close
wk = np.arange(6, D, 7)
inv = []
for w in wk:
    e = eta[:, w]
    inv.append(pd.DataFrame({
        "snapshot_date": dates[w], "sku_id": products.sku_id.to_numpy()[sku_ix],
        "territory_id": np.array([t[0] for t in TERRITORIES])[ter_ix],
        "on_hand_units": close[:, w], "received_units": recv[:, w - 6:w + 1].sum(1),
        "on_order_units": on_order[:, w],
        "next_eta": [(dates[0] + pd.Timedelta(days=int(x))).date() if x >= 0 else None for x in e],
        "days_out_of_stock": (close[:, w - 6:w + 1] == 0).sum(1)}))
pd.concat(inv).to_csv(RAW / "inventory_snapshots.csv", index=False)

# ---------- weekly store targets, set from plan rather than from results
net = expected * products.list_price.to_numpy()[sku_ix][:, None] * .93
rows = []
for t in range(T):
    s = stores[stores.territory_id == TERRITORIES[t][0]]
    plan = net[ter_ix == t].sum(0).reshape(-1, 7).sum(1)
    share = (s["size"] / s["size"].sum()).to_numpy() * rng.normal(1.0, .07, len(s))
    for w, p in enumerate(plan):
        rows += [(dates[w * 7].date(), sid, round(p * sh, -2)) for sid, sh in zip(s.store_id, share)]
pd.DataFrame(rows, columns=["week_start", "store_id", "target_net_sales"]).to_csv(RAW / "store_targets.csv", index=False)

products.to_csv(RAW / "products.csv", index=False)
stores.drop(columns="size").to_csv(RAW / "stores.csv", index=False)
pd.DataFrame([t[:2] for t in TERRITORIES], columns=["territory_id", "territory_name"]).to_csv(RAW / "territories.csv", index=False)
ev = pd.DataFrame(events, columns=["i", "event", "s", "e"])
ev["sku_id"] = products.sku_id.to_numpy()[sku_ix[ev.i]]
ev["territory_id"] = np.array([t[0] for t in TERRITORIES])[ter_ix[ev.i]]
ev["start_date"], ev["end_date"] = dates[ev.s], dates[ev.e]
ev[["event", "sku_id", "territory_id", "start_date", "end_date"]].to_csv(TRUTH / "planted_events.csv", index=False)
print(f"raw sales lines: {len(raw):,} (true lines {clean_n:,}); inventory snapshots: {len(wk)*N:,}")
