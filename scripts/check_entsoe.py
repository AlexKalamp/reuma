"""Gaps, duplicates and resolution changes in the downloaded ENTSO-E files.

No 2026 values are printed, only whether they are there.
"""

from datetime import date
from pathlib import Path

import pandas as pd

from reuma.days import ATHENS
from reuma.quality import duplicates, incomplete_days, to_hourly
from reuma.sources.entsoe import DATASETS, parse

FOLDER = Path("data/raw/entsoe")


def read(dataset: str) -> pd.DataFrame:
    return pd.concat([parse(p.read_text()) for p in sorted(FOLDER.glob(f"{dataset}_2*.xml"))])


def longest_flat_run(hourly: pd.Series) -> tuple[int, pd.Timestamp]:
    """Left-out values are read as repeats, so a long flat run could be a hidden gap."""
    runs = hourly.groupby((hourly != hourly.shift()).cumsum()).transform("size")
    return int(runs.max()), runs.idxmax()


def main() -> None:
    for dataset in DATASETS:
        for series, raw in read(dataset).groupby("series"):
            print(f"\n=== {dataset} / {series}: {raw['time'].min()} to {raw['time'].max()}")
            days = raw["time"].dt.tz_convert(ATHENS).dt.date
            print(days.groupby(raw["minutes"]).agg(["min", "max", "size"]).to_string())
            repeated = duplicates(raw)
            print(f"duplicates: {len(repeated)}, with different values: {repeated.conflict.sum()}")
            hourly = to_hourly(raw)
            # Files are cut at UTC quarters, so the first and last Athens days are partial.
            missing = incomplete_days(hourly, date(2023, 1, 2), days.max())
            print(f"incomplete days: {len(missing)}, missing hours: {missing.missing.sum()}")
            print(missing.head(40).to_string() if len(missing) else "")
            if series == "load":
                print("longest flat run, hours:", *longest_flat_run(hourly))
                print("zero or negative hours:", int((hourly <= 0).sum()))


if __name__ == "__main__":
    main()
