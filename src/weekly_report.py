"""Build the weekly Excel report from the warehouse. Every KPI is a live formula over the Data sheets.

Usage: python src/weekly_report.py [YYYY-MM-DD]   (any date in the week to report; default: latest)
"""
import sys
import duckdb
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.formatting.rule import CellIsRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter as L
from config import DB, REPORTS, OVERSTOCK_DAYS

con = duckdb.connect(str(DB), read_only=True)
latest = con.execute("SELECT MAX(week_start) FROM mart_weekly").fetchone()[0]
week = pd.Timestamp(sys.argv[1]) if len(sys.argv) > 1 else pd.Timestamp(latest)
week = week - pd.Timedelta(days=week.dayofweek)
if week > pd.Timestamp(latest):
    sys.exit(f"No data for the week of {week.date()}. Latest week is {latest}.")
since = week - pd.Timedelta(weeks=25)          # lets B4 step back 12 weeks with full averages
weekly = con.execute("SELECT * FROM mart_weekly WHERE week_start BETWEEN ? AND ? ORDER BY 1,2,3", [since, week]).df()
store = con.execute("""SELECT week_start, store_name, territory, format, net_sales, target_net_sales
    FROM mart_store_weekly WHERE week_start BETWEEN ? AND ? ORDER BY 1,3,2""", [since, week]).df()
risk = con.execute("""SELECT p.sku_name, p.category, t.territory_name, r.status, r.reason, r.on_hand_units, r.on_order_units,
        r.daily_units, r.days_of_cover, r.days_to_stock, r.value_at_risk, r.snapshot_date
    FROM sku_risk r JOIN dim_product p USING (sku_id) JOIN dim_territory t USING (territory_id)
    WHERE r.status <> 'Healthy' ORDER BY r.value_at_risk DESC""").df()
con.close()

FONT = "Arial"
HEAD, FILL = Font(name=FONT, bold=True, color="FFFFFF", size=10), PatternFill("solid", fgColor="1F3A5F")
LINE = Border(bottom=Side(style="thin", color="D9DEE5"))
INR, PCT, INT, ONE = '"₹"#,##0;[Red]-"₹"#,##0;"-"', '0.0%;[Red]-0.0%;0.0%', '#,##0', '#,##0.0'
wb = Workbook()


def header(ws, row, labels, col=1):
    for j, t in enumerate(labels):
        c = ws.cell(row, col + j, t)
        c.font, c.fill = HEAD, FILL
        c.alignment = Alignment(horizontal="left" if j == 0 else "center", vertical="center", wrap_text=True)
    ws.row_dimensions[row].height = 30


def title(ws, text, sub):
    ws["A1"], ws["A2"] = text, sub
    ws["A1"].font, ws["A2"].font = Font(name=FONT, bold=True, size=14), Font(name=FONT, size=10, color="5B6470")
    ws.sheet_view.showGridLines = False


def put(ws, ref, v, fmt=None, bold=False):
    c = ws[ref]
    c.value, c.font, c.border = v, Font(name=FONT, size=10, bold=bold), LINE
    if fmt:
        c.number_format = fmt
    return c


def dump(name, df, fmts):
    ws = wb.create_sheet(name)
    header(ws, 1, list(df.columns))
    for r in df.itertuples(index=False):
        ws.append([v.to_pydatetime() if isinstance(v, pd.Timestamp) else v for v in r])
    for j, c in enumerate(df.columns, 1):
        ws.column_dimensions[L(j)].width = 17
        for cell in ws[L(j)][1:]:
            cell.font = Font(name=FONT, size=10)
            if c in fmts:
                cell.number_format = fmts[c]
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


s, t, st, rk = wb.active, wb.create_sheet("Territory"), wb.create_sheet("Stores"), wb.create_sheet("SKU Risk")
s.title = "Summary"
dump("Data_Weekly", weekly, {"week_start": "dd-mmm-yy", **{c: '#,##0' for c in weekly.columns[3:]}})
dump("Data_Stores", store, {"week_start": "dd-mmm-yy", "net_sales": '#,##0', "target_net_sales": '#,##0'})
n, m = len(weekly) + 1, len(store) + 1
W = {c: f"Data_Weekly!${L(j)}$2:${L(j)}${n}" for j, c in enumerate(weekly.columns, 1)}
S = {c: f"Data_Stores!${L(j)}$2:${L(j)}${m}" for j, c in enumerate(store.columns, 1)}


def wsum(col, date, extra=""):
    return f"SUMIFS({W[col]},{W['week_start']},{date}{extra})"


def w4(col, date, extra=""):
    return f'SUMIFS({W[col]},{W["week_start"]},"<="&{date},{W["week_start"]},">"&{date}-28{extra})'


# ---------- Summary
title(s, "Weekly retail performance report", "Synthetic data. All figures recalculate from the Data sheets.")
put(s, "A4", "Week starting", bold=True)
c = put(s, "B4", week.to_pydatetime(), "dd-mmm-yyyy", True)
c.font, c.fill = Font(name=FONT, size=10, bold=True, color="0000FF"), PatternFill("solid", fgColor="FFF6CC")
put(s, "C4", "Change B4 to any Monday from the last 12 weeks. SKU Risk stays on the latest snapshot.").border = Border()
header(s, 6, ["KPI", "This week", "Last week", "Change", "13-week average"])
rows = [("Gross sales", "gross_sales", INR), ("Net sales", "net_sales", INR), ("Units sold", "units", INT),
        ("Gross profit", "gross_profit", INR)]
r = 7
for lab, col, fmt in rows:
    put(s, f"A{r}", lab)
    put(s, f"B{r}", "=" + wsum(col, "$B$4"), fmt)
    put(s, f"C{r}", "=" + wsum(col, "$B$4-7"), fmt)
    put(s, f"D{r}", f"=IF(C{r}=0,0,B{r}/C{r}-1)", PCT)
    put(s, f"E{r}", f'=SUMIFS({W[col]},{W["week_start"]},"<="&$B$4,{W["week_start"]},">"&$B$4-91)/13', fmt)
    r += 1
ratio = [("Discount rate", lambda d: f"{wsum('discount_amount', d)}/{wsum('gross_sales', d)}", PCT, "pt"),
         ("Gross margin", lambda d: f"{wsum('gross_profit', d)}/{wsum('net_sales', d)}", PCT, "pt"),
         ("Target attainment", lambda d: f"SUMIFS({S['net_sales']},{S['week_start']},{d})/SUMIFS({S['target_net_sales']},{S['week_start']},{d})", PCT, "pt"),
         ("Inventory value (close)", lambda d: wsum("inventory_value", d), INR, "rel"),
         ("Inventory days (4-week)", lambda d: f"({w4('inventory_value', d)}/4)*28/{w4('cogs', d)}", ONE, "rel"),
         ("Stock turnover (4-week, annualised)", lambda d: f"{w4('cogs', d)}*13/({w4('inventory_value', d)}/4)", '0.0"x"', "rel"),
         ("On-shelf availability", lambda d: f"1-{wsum('out_of_stock_days', d)}/{wsum('sku_days', d)}", PCT, "pt")]
for lab, fn, fmt, kind in ratio:
    put(s, f"A{r}", lab)
    put(s, f"B{r}", f"=IFERROR({fn('$B$4')},0)", fmt)
    put(s, f"C{r}", f"=IFERROR({fn('($B$4-7)')},0)", fmt)
    put(s, f"D{r}", f"=(B{r}-C{r})*100" if kind == "pt" else f"=IF(C{r}=0,0,B{r}/C{r}-1)", '+0.0" pt";[Red]-0.0" pt"' if kind == "pt" else PCT)
    put(s, f"E{r}", None)
    r += 1
r += 1
header(s, r, ["SKU risk", "SKU-territories", "Value at risk"])
k = len(risk) + 4
for lab in ("Stockout", "Stockout risk", "Overstock", "Outlier"):
    r += 1
    put(s, f"A{r}", lab)
    put(s, f"B{r}", f"=COUNTIF('SKU Risk'!$D$5:$D${k},A{r})", INT)
    put(s, f"C{r}", f"=SUMIFS('SKU Risk'!$K$5:$K${k},'SKU Risk'!$D$5:$D${k},A{r})", INR)
r += 1
put(s, f"A{r}", "Total", bold=True)
put(s, f"B{r}", f"=SUM(B{r-4}:B{r-1})", INT, True)
put(s, f"C{r}", f"=SUM(C{r-4}:C{r-1})", INR, True)
put(s, f"A{r+2}", f"Stockout value is net sales likely lost before restock. Overstock value is the cost of units above {OVERSTOCK_DAYS} days of cover.").border = Border()
# trend block behind the chart
header(s, 6, ["Week", "Net sales", "Target"], 8)
for i in range(13):
    q = 7 + i
    put(s, f"H{q}", f"=$B$4-{(12 - i) * 7}", "dd-mmm")
    put(s, f"I{q}", "=" + wsum("net_sales", f"H{q}"), INR)
    put(s, f"J{q}", f"=SUMIFS({S['target_net_sales']},{S['week_start']},H{q})", INR)
ch = LineChart()
ch.title, ch.height, ch.width = "Net sales against target, 13 weeks", 8, 17
ch.add_data(Reference(s, min_col=9, max_col=10, min_row=6, max_row=19), titles_from_data=True)
ch.set_categories(Reference(s, min_col=8, min_row=7, max_row=19))
ch.x_axis.number_format, ch.y_axis.number_format = "dd-mmm", '"₹"#,##0,"K"'
ch.roundedCorners, ch.title.overlay, ch.legend.overlay, ch.legend.position = False, False, False, "b"
ch.x_axis.delete = ch.y_axis.delete = False
for ser, colr in zip(ch.series, ("2A78D6", "8A8F98")):
    ser.graphicalProperties.line.solidFill, ser.graphicalProperties.line.width, ser.smooth = colr, 25000, False
s.add_chart(ch, "H21")
for col, wd in zip("ABCDEFGHIJ", (36, 16, 16, 12, 17, 3, 3, 11, 15, 15)):
    s.column_dimensions[col].width = wd

# ---------- Territory
title(t, "Territory scorecard", "Week selected on the Summary sheet")
header(t, 4, ["Territory", "Net sales", "Last week", "Change", "Target", "Attainment", "Gross margin", "Discount rate", "Inventory days (4-week)", "Availability"])
terr = sorted(weekly.territory.unique())
for i, name in enumerate(terr):
    q, x = 5 + i, f",{W['territory']},$A{5 + i}"
    put(t, f"A{q}", name)
    put(t, f"B{q}", "=" + wsum("net_sales", "Summary!$B$4", x), INR)
    put(t, f"C{q}", "=" + wsum("net_sales", "Summary!$B$4-7", x), INR)
    put(t, f"D{q}", f"=IF(C{q}=0,0,B{q}/C{q}-1)", PCT)
    put(t, f"E{q}", f"=SUMIFS({S['target_net_sales']},{S['week_start']},Summary!$B$4,{S['territory']},$A{q})", INR)
    put(t, f"F{q}", f"=IF(E{q}=0,0,B{q}/E{q})", PCT)
    put(t, f"G{q}", f"=IFERROR({wsum('gross_profit', 'Summary!$B$4', x)}/B{q},0)", PCT)
    put(t, f"H{q}", f"=IFERROR({wsum('discount_amount', 'Summary!$B$4', x)}/{wsum('gross_sales', 'Summary!$B$4', x)},0)", PCT)
    put(t, f"I{q}", f"=IFERROR(({w4('inventory_value', 'Summary!$B$4', x)}/4)*28/{w4('cogs', 'Summary!$B$4', x)},0)", ONE)
    put(t, f"J{q}", f"=IFERROR(1-{wsum('out_of_stock_days', 'Summary!$B$4', x)}/{wsum('sku_days', 'Summary!$B$4', x)},0)", PCT)
q = 5 + len(terr)
put(t, f"A{q}", "Total", bold=True)
for col in "BCE":
    put(t, f"{col}{q}", f"=SUM({col}5:{col}{q-1})", INR, True)
put(t, f"D{q}", f"=IF(C{q}=0,0,B{q}/C{q}-1)", PCT, True)
put(t, f"F{q}", f"=IF(E{q}=0,0,B{q}/E{q})", PCT, True)
for j in range(1, 11):
    t.column_dimensions[L(j)].width = 15

# ---------- Stores
title(st, "Store sales against target", "Week selected on the Summary sheet. Red is below 95% of target.")
header(st, 4, ["Store", "Territory", "Format", "Net sales", "Target", "Variance", "Attainment"])
names = store[store.week_start == week]
for i, x in enumerate(names.itertuples(index=False)):
    q = 5 + i
    put(st, f"A{q}", x.store_name); put(st, f"B{q}", x.territory); put(st, f"C{q}", x.format)
    put(st, f"D{q}", f"=SUMIFS({S['net_sales']},{S['week_start']},Summary!$B$4,{S['store_name']},$A{q})", INR)
    put(st, f"E{q}", f"=SUMIFS({S['target_net_sales']},{S['week_start']},Summary!$B$4,{S['store_name']},$A{q})", INR)
    put(st, f"F{q}", f"=D{q}-E{q}", INR)
    put(st, f"G{q}", f"=IF(E{q}=0,0,D{q}/E{q})", PCT)
st.conditional_formatting.add(f"G5:G{4 + len(names)}", CellIsRule(operator="lessThan", formula=["0.95"], font=Font(color="C00000", bold=True)))
for j, wd in enumerate((20, 13, 13, 15, 15, 15, 13), 1):
    st.column_dimensions[L(j)].width = wd
st.freeze_panes = "A5"
st.auto_filter.ref = f"A4:G{4 + len(names)}"

# ---------- SKU Risk
snap = pd.Timestamp(risk.snapshot_date.iloc[0]).strftime("%d %b %Y")
title(rk, "Flagged SKUs", f"Snapshot at close on {snap}, sorted by value at risk")
header(rk, 4, ["SKU", "Category", "Territory", "Status", "Reason", "On hand", "On order", "Daily units", "Days of cover", "Days to stock", "Value at risk"])
fm = [None] * 5 + [INT, INT, '0.00', ONE, INT, INR]
for i, x in enumerate(risk.drop(columns="snapshot_date").itertuples(index=False)):
    for j, v in enumerate(x):
        put(rk, f"{L(j+1)}{5+i}", v, fm[j])
for word, colr in (("Stockout", "FBE3E3"), ("Stockout risk", "FDECD8"), ("Overstock", "FFF6CC"), ("Outlier", "E3EDFB")):
    rk.conditional_formatting.add(f"D5:D{k}", FormulaRule(formula=[f'$D5="{word}"'], fill=PatternFill("solid", bgColor=colr)))
for j, wd in enumerate((26, 15, 12, 15, 33, 10, 10, 11, 11, 11, 14), 1):
    rk.column_dimensions[L(j)].width = wd
rk.freeze_panes = "A5"
rk.auto_filter.ref = f"A4:K{k}"

for ws in wb.worksheets:
    ws.page_setup.orientation, ws.page_setup.fitToWidth, ws.page_setup.fitToHeight = "landscape", 1, 0
    ws.sheet_properties.pageSetUpPr.fitToPage = True
path = REPORTS / f"weekly_report_{week.date()}.xlsx"
wb.save(path)
print("saved", path.relative_to(REPORTS.parent))
