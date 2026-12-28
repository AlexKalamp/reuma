"""Save the 2025 backtest numbers shown on the website's Method page. Run backtest_2025.py first."""

import json
from pathlib import Path

import pandas as pd

from reuma.days import ATHENS
from reuma.evaluate.metrics import score

NAMES = {"blend": "ours", "official": "official", "last_week": "last_week"}

if __name__ == "__main__":
    table = pd.read_pickle("data/cache/backtest_2025.pkl")
    month = table.index.tz_convert(ATHENS).month
    result = {"year": 2025, "all": {}, "by_month": {}}
    for column, name in NAMES.items():
        total = score(table["actual"], table[column])
        result["all"][name] = {k: round(float(total[k]), 2) for k in ("MAE", "MAPE", "bias")}
        errors = (table[column] - table["actual"]).abs().groupby(month).mean()
        result["by_month"][name] = [round(float(v), 1) for v in errors]
    path = Path("site/src/backtest-2025.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=1) + "\n")
