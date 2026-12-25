# Retail Performance Dashboard: Sales Insights and SKU Risk Detection

An end-to-end retail analytics project: a SQL star schema and Python preprocessing over **160K sales lines**, a Power BI report with 31 DAX measures, Python anomaly detection for stockouts, overstock and outlier SKUs, and an automated weekly Excel report.

**[Open the live dashboard](https://ishak110202.github.io/retail-performance-dashboard/)**

![Overview page with KPIs, weekly sales against target and the SKUs to act on first](docs/screenshots/overview.png)

| Stores | SKU risk |
|---|---|
| ![Store sales against target](docs/screenshots/stores.png) | ![Flagged SKUs by status and value](docs/screenshots/sku-risk.png) |

**Stack:** Python (pandas, scikit-learn), SQL (DuckDB), Power BI, DAX, Excel, JavaScript (D3)

> **The data is synthetic.** `src/generate_data.py` simulates 77 weeks of demand, replenishment and lost sales for 120 SKUs, 40 stores and 5 territories, then adds typical extract errors and a set of planted problems. The numbers describe no real company.

## What it found (13 weeks to 20 Dec 2026)

- Net sales were ₹35.7M, 4.7% above target and 6.6% above the same weeks last year.
- 86 of 600 SKU-territory pairs are flagged: ₹148K of sales at risk from low stock, and ₹529K tied up in stock above 90 days of cover.
- 12 of the 13 stockouts are waiting on an overdue delivery, so supplier follow-up matters more than new orders.
- Aloe Roll-On in South holds 285 days of cover, 36% of all excess stock value.

## How it works

```
raw CSV extracts -> pandas cleaning -> DuckDB star schema -> SQL marts -> anomaly detection
                                                                  |-> Power BI (powerbi/)
                                                                  |-> weekly Excel report (reports/)
                                                                  |-> live web dashboard (docs/)
```

| Step | File |
|---|---|
| Simulate raw extracts | `src/generate_data.py` |
| Clean 162K raw rows and log every fix | `src/preprocess.py` |
| Build 4 dimensions, 3 facts, 3 marts | `sql/01_schema.sql`, `02_load.sql`, `03_marts.sql` |
| Flag and value SKU risk | `src/detect_anomalies.py` |
| Score detection against planted problems | `src/score_detection.py` |
| Reconcile the whole pipeline (8 checks) | `src/checks.py` |
| Build the weekly Excel report | `src/weekly_report.py` |
| Refresh the web dashboard data | `src/build_dashboard.py` |
| Answer ad hoc questions | `sql/adhoc/`, `src/run_adhoc.py` |

## Run it

```bash
pip install -r requirements.txt
python run_pipeline.py                # add --regenerate to rebuild the raw data
python src/run_adhoc.py 02            # one ad hoc query
python src/weekly_report.py 2026-11-02  # report for an earlier week
```

To automate it, schedule `run_weekly.bat` in Windows Task Scheduler, or use the GitHub Actions workflow in `.github/workflows`, which runs every Monday at 08:00 IST. To open the report in Power BI, see [`powerbi/README.md`](powerbi/README.md).

## Web dashboard

`docs/` is a static site with no server or build step. Open `docs/index.html` locally, or host it on GitHub Pages. It has three pages (Overview, Stores, SKU risk), filters for period, territory and category, drill-down to 77 weeks of history for each flagged SKU, CSV download and dark mode. Filtered views have their own link, so they can be shared.

## KPI definitions

| KPI | Definition |
|---|---|
| Gross sales | Units x list price |
| Net sales | Gross sales less discounts and returns |
| Inventory days | Average weekly inventory at cost x days in period / COGS |
| Stock turnover | Annualised COGS / average weekly inventory at cost |
| Gross margin | (Net sales - COGS) / net sales |
| Target attainment | Net sales / weekly store target |

## Anomaly detection

| Flag | Rule | Value at risk |
|---|---|---|
| Stockout | No stock at the latest snapshot | Net sales lost until restock |
| Stockout risk | Cover ends before the next delivery; overdue orders count as a full new lead time | Net sales lost in the gap |
| Overstock | More than 90 days of cover | Cost of units above 90 days |
| Outlier | Weekly units far outside a seasonally adjusted expectation (gamma-Poisson tail, z > 3.5), or unusual discount, margin or returns (Isolation Forest) | None assigned |

Because the problems are planted, detection can be scored:

| Planted problem | Planted | Found | Note |
|---|---|---|---|
| Open supply gaps | 14 | 14 | |
| Margin leaks | 10 | 10 | The Isolation Forest also flagged 7 normal SKUs |
| Over-buys | 18 | 15 | The others had sold below 90 days of cover |
| Demand spikes | 60 | 46 | 88% precision |
| Demand drops | 30 | 3 | Most SKUs sell about 5 units a week, so one bad week looks like chance |

## Limits

- One week of low sales is not detectable at this volume. Testing drops over 3 to 4 weeks would help.
- Returned goods are treated as written off.
- Targets are set per store, so attainment ignores product filters.
