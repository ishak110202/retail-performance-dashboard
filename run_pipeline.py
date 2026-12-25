"""Run the whole pipeline. Add --regenerate to rebuild the synthetic raw data first."""
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).parent / "src"
steps = ["preprocess.py", "build_warehouse.py", "detect_anomalies.py", "score_detection.py", "checks.py", "weekly_report.py", "build_dashboard.py"]
if "--regenerate" in sys.argv or not (SRC.parent / "data" / "raw" / "sales_lines.csv").exists():
    steps.insert(0, "generate_data.py")
for s in steps:
    print(f"\n== {s}", flush=True)
    subprocess.run([sys.executable, str(SRC / s)], check=True)
