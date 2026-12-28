"""Build the model inputs for every target day up to the end of 2025 and store them locally.

Run fetch_entsoe.py and fetch_weather.py first. Days that cannot be built are listed, not guessed.
"""

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from score_benchmarks import load_table

from reuma.features import InputGap, day_table
from reuma.weather import FIRST_TARGET, for_target

WEATHER = Path("data/cache/weather")
OUTPUT = Path("data/cache")
LAST_TARGET = date(2025, 12, 31)


def build(benchmarks: pd.DataFrame, weather: dict, *, morning: bool) -> pd.DataFrame:
    tables, skipped, filled = [], [], 0
    # The first week only supplies the weather that later days are compared with.
    for stamp in pd.date_range(FIRST_TARGET + timedelta(days=7), LAST_TARGET):
        target = stamp.date()
        try:
            table = day_table(target, benchmarks["actual"], weather, morning=morning)
        except InputGap as problem:
            skipped.append(str(problem))
            continue
        filled += table.attrs["filled_hours"] > 0
        table.attrs = {}
        table["target"] = target
        tables.append(table)
    rows = pd.concat(tables)
    rows["actual"] = benchmarks["actual"].reindex(rows.index)
    print(f"morning={morning}: {len(tables)} days, {filled} with a filled gap, skipped: {skipped}")
    return rows


if __name__ == "__main__":
    benchmarks = load_table()
    benchmarks.to_pickle(OUTPUT / "benchmarks.pkl")
    days = pd.date_range(FIRST_TARGET, LAST_TARGET)
    weather = {day.date(): for_target(day.date(), WEATHER) for day in days}
    build(benchmarks, weather, morning=True).to_pickle(OUTPUT / "inputs.pkl")
    build(benchmarks, weather, morning=False).to_pickle(OUTPUT / "inputs_no_morning.pkl")
