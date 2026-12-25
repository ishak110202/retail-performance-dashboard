"""Score detection against the planted problems in data/truth/. Works only because the data is synthetic."""
import pandas as pd
from config import PROCESSED, TRUTH, END, RECENT_WEEKS

K = ["sku_id", "territory_id"]
t = pd.read_csv(TRUTH / "planted_events.csv", parse_dates=["start_date", "end_date"])
risk = pd.read_csv(PROCESSED / "sku_risk.csv")
an = pd.read_csv(PROCESSED / "sku_anomalies.csv", parse_dates=["week_start"])
rows = []


def recall(name, truth, flagged, note):
    hit = truth[K].drop_duplicates().merge(flagged[K].drop_duplicates(), on=K)
    rows.append((name, len(truth), len(hit), round(len(hit) / len(truth), 3), note))


end = pd.Timestamp(END)
recall("Open supply gaps", t[(t.event == "supply_gap") & (t.end_date == end)],
       risk[risk.status.isin(["Stockout", "Stockout risk"])], "flagged stockout or stockout risk")
recall("Over-buys", t[t.event == "over_buy"], risk[risk.status == "Overstock"], "still above 90 days of cover")
recall("Margin leaks", t[t.event == "margin_leak"], risk[risk.reason.str.startswith("Unusual", na=False)], "flagged by Isolation Forest")
for ev, d in (("demand_spike", "Spike"), ("demand_drop", "Drop")):
    s = t[t.event == ev].rename(columns={"start_date": "week_start"})
    f = an[an.direction == d]
    hit = s.merge(f, on=K + ["week_start"])
    rows.append((f"Demand {d.lower()}s", len(s), len(hit), round(len(hit) / len(s), 3),
                 f"{len(f)} SKU-weeks flagged, precision {len(hit) / len(f):.0%}"))
out = pd.DataFrame(rows, columns=["check", "planted", "found", "recall", "note"])
out.to_csv(PROCESSED / "detection_scorecard.csv", index=False)
print(out.to_string(index=False))
