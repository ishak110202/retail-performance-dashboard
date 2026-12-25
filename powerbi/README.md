# Opening the Power BI report

1. Run the pipeline once, or use the CSV files already in `data/processed`.
2. Open `RetailPerformance.pbip` in a current version of Power BI Desktop. If it won't open, turn on *Power BI Project (.pbip) save option* and *Store reports using enhanced metadata format (PBIR)* under File > Options > Preview features, where those options are listed.
3. Go to Transform data > Edit parameters and set `DataFolder` to the full path of your `data\processed\` folder. **Keep the final backslash.**
4. Apply changes, then Refresh.
5. To share a single file, use File > Save as > `.pbix`.

| Page | What it answers | Interaction |
|---|---|---|
| Executive overview | Are we on plan, and is stock healthy? | Week, territory and category slicers, synced across pages |
| Territory and stores | Who is executing, who is behind? | Click a territory to filter stores |
| SKU risk | Which SKUs need action, and what is each worth? | Right-click a row > Drill through > SKU detail |
| SKU detail (hidden) | What happened to this SKU? | Reached by drill-through |

`measures.dax` is a readable copy of all 31 measures. The model is a star schema: `dim_date`, `dim_product`, `dim_store` and `dim_territory` filter `fact_sales`, `fact_inventory`, `fact_target`, `sku_risk` and `sku_anomalies`.
