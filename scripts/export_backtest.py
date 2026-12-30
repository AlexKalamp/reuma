"""Save the 2025 backtest numbers shown on the website's Method page. Run backtest_2025.py first."""

import json
from pathlib import Path

import pandas as pd

from reuma.days import ATHENS
from reuma.evaluate.metrics import score

NAMES = {"blend": "ours", "official": "official", "last_week": "last_week"}
MODELS = ["ridge", "lightgbm", "blend"]
WITHOUT = {"no this morning": "morning", "no holidays": "holidays", "no weather": "weather"}


def rounded(values: pd.Series) -> list[float]:
    return [round(float(value), 1) for value in values]


def typical_day(table: pd.DataFrame) -> dict:
    """The 24-hour day whose average error is closest to the year's median: a rule, not a pick."""
    days = pd.Series(table.index.tz_convert(ATHENS).date, index=table.index)
    errors = table[MODELS].sub(table["actual"], axis=0).abs().groupby(days).mean()
    distance = (errors["blend"] - errors["blend"].median()).abs()
    day = distance[days.value_counts().reindex(distance.index) == 24].idxmin()
    rows = table[(days == day).to_numpy()]
    columns = [*MODELS, "actual", "low", "high"]
    return {
        "date": str(day),
        "errors": {name: round(float(errors.loc[day, name]), 1) for name in MODELS},
        **{name: rounded(rows[name]) for name in columns},
    }


if __name__ == "__main__":
    table = pd.read_pickle("data/cache/backtest_2025.pkl")
    local = table.index.tz_convert(ATHENS)
    errors = table.sub(table["actual"], axis=0).abs()
    result = {"year": 2025, "all": {}, "by_month": {}, "by_hour": {}}
    for column, name in NAMES.items():
        total = score(table["actual"], table[column])
        result["all"][name] = {k: round(float(total[k]), 2) for k in ("MAE", "MAPE", "bias")}
        result["by_month"][name] = rounded(errors[column].groupby(local.month).mean())
        result["by_hour"][name] = rounded(errors[column].groupby(local.hour).mean())
    result["models"] = {name: round(float(errors[name].mean()), 1) for name in MODELS}
    result["without"] = {
        name: round(float(errors[column].mean()), 1) for column, name in WITHOUT.items()
    }
    result["typical_day"] = typical_day(table)
    path = Path("site/src/backtest-2025.json")
    path.write_text(json.dumps(result, indent=1) + "\n")
