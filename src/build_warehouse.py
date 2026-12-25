"""Run the SQL files in order against DuckDB, then export the star schema for Power BI."""
import duckdb
from config import DB, SQL, RAW, PROCESSED, START, END

DB.unlink(missing_ok=True)
con = duckdb.connect(str(DB))
for f in ("01_schema.sql", "02_load.sql", "03_marts.sql"):
    q = (SQL / f).read_text(encoding="utf-8")
    for k, v in {"RAW": RAW.as_posix(), "PROCESSED": PROCESSED.as_posix(), "START": START, "END": END}.items():
        q = q.replace("${" + k + "}", v)
    con.execute(q)
for t in ("dim_territory", "dim_store", "dim_product", "dim_date", "fact_sales", "fact_inventory", "fact_target"):
    con.execute(f"COPY {t} TO '{(PROCESSED / (t + '.csv')).as_posix()}' (HEADER)")
    print(f"  {t:<16}{con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]:>9,}")
con.close()
