"""Paths and business rules used across the pipeline. Change thresholds here only."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
TRUTH = ROOT / "data" / "truth"
REPORTS = ROOT / "reports"
SQL = ROOT / "sql"
DB = ROOT / "data" / "retail.duckdb"

SEED = 42
START, END = "2025-06-30", "2026-12-20"   # Monday to Sunday, 77 full weeks

OVERSTOCK_DAYS = 90      # days of cover above which stock counts as excess
VELOCITY_DAYS = 28       # window for the current daily sales rate
BASELINE_WEEKS = 8       # trailing weeks behind each weekly expectation
OUTLIER_Z = 3.5          # |z| above which a SKU-week is an outlier
RECENT_WEEKS = 4         # an outlier counts towards current SKU status this long
PROFILE_WEEKS = 13       # window for the Isolation Forest SKU profile
CONTAMINATION = 0.03     # share of SKU profiles the Isolation Forest may flag

for _p in (RAW, PROCESSED, TRUTH, REPORTS):
    _p.mkdir(parents=True, exist_ok=True)
