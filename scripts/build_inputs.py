"""Build the model inputs for every target day up to the end of 2025 and store them locally.

Run fetch_entsoe.py and fetch_weather.py first. Days that cannot be built are listed, not guessed.
"""

from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from score_benchmarks import load_table

from reuma.training import build_rows
from reuma.weather import FIRST_TARGET, for_target

WEATHER = Path("data/cache/weather")
OUTPUT = Path("data/cache")
LAST_TARGET = date(2025, 12, 31)


if __name__ == "__main__":
    benchmarks = load_table()
    benchmarks.to_pickle(OUTPUT / "benchmarks.pkl")
    days = pd.date_range(FIRST_TARGET, LAST_TARGET)
    weather = {day.date(): for_target(day.date(), WEATHER) for day in days}
    # The first week only supplies the weather that later days are compared with.
    first = FIRST_TARGET + timedelta(days=7)
    for morning, name in ((True, "inputs.pkl"), (False, "inputs_no_morning.pkl")):
        rows, skipped = build_rows(
            benchmarks["actual"], weather, first, LAST_TARGET, morning=morning
        )
        rows.to_pickle(OUTPUT / name)
        print(f"{name}: {rows['target'].nunique()} days, skipped: {skipped}")
