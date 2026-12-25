"""Run one ad hoc query and print it. Usage: python src/run_adhoc.py 02   (or no argument to run all)"""
import sys
import duckdb
from config import DB, SQL

con = duckdb.connect(str(DB), read_only=True)
want = sys.argv[1] if len(sys.argv) > 1 else ""
for f in sorted((SQL / "adhoc").glob(f"{want}*.sql")):
    q = f.read_text(encoding="utf-8")
    print("\n" + q.splitlines()[0].lstrip("- "))
    print(con.execute(q).df().to_string(index=False))
