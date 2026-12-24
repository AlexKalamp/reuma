"""Compare ADMIE's hourly "net load" with its own day-ahead forecast, on the 2023-2025 sample.

Run scripts/fetch_admie.py first. ADMIE's load uses Athens hours and its forecast uses Brussels
hours, so forecast hour h is compared with load hour h + 1. The last forecast hour is dropped.
"""

import re
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import openpyxl
import pandas as pd
import xlrd

RAW = Path("data/raw/admie")
FIGURE = Path("data/cache/admie_load_vs_forecast.png")


def read_load(path: Path) -> np.ndarray:
    """Net load plus the flow to Crete (stored as a negative number), for 24 hours."""
    sheet = xlrd.open_workbook(path).sheet_by_index(0)
    rows = [sheet.row_values(i) for i in range(sheet.nrows)]
    dated = [row for row in rows if any(re.fullmatch(r"\d\d-\d\d-\d{4}", str(c)) for c in row)]
    without_crete, to_crete = (np.array(row[-25:-1], dtype=float) for row in dated)
    return without_crete - to_crete


def read_forecast(path: Path) -> np.ndarray:
    """Hourly means of the 48 half-hours or 96 quarter-hours."""
    sheet = openpyxl.load_workbook(path, data_only=True).worksheets[0]
    rows = [[c for c in r if isinstance(c, int | float)] for r in sheet.iter_rows(values_only=True)]
    values = [row for row in rows if len(row) >= 48][-1]
    steps = 96 if len(values) >= 96 else 48
    return np.array(values[-steps:], dtype=float).reshape(24, -1).mean(axis=1)


def main() -> None:
    load, forecast = {}, {}
    for day in pd.date_range("2023-01-01", "2025-12-31", freq="8D"):
        name = f"{day:%Y%m%d}"
        load[day] = read_load(RAW / f"{name}_RealTimeSCADASystemLoad_01.xls")[1:]
        path = RAW / f"{name}_ISP1DayAheadLoadForecast_01.xlsx"
        forecast[day] = read_forecast(path)[:-1]
    load, forecast = pd.DataFrame(load).T, pd.DataFrame(forecast).T
    gap = forecast - load
    summary = pd.DataFrame(
        {"night": gap[[1, 2, 3, 4]].mean(axis=1), "midday": gap[[11, 12, 13]].mean(axis=1)}
    )
    print(len(gap), "days; forecast minus load, MW")
    print(summary.groupby(summary.index.year).mean().round().to_string())

    fig, ax = plt.subplots(figsize=(8, 4.2), layout="constrained")
    hours = np.arange(1, 24)
    ax.plot(
        hours,
        forecast.mean(),
        color="#1f5fa8",
        lw=2,
        label="ADMIE day-ahead forecast (total demand)",
    )
    ax.plot(
        hours, load.mean(), color="#c2541b", lw=2, ls="--", label='ADMIE hourly "net load" file'
    )
    ax.set(xlabel="Hour of day, Athens time", ylabel="MW", ylim=(0, None), xticks=range(0, 25, 3))
    ax.set_title(
        "ADMIE's load file is far below total demand at midday\n"
        f"Average of {len(gap)} sample days, 2023-2025",
        loc="left",
        fontsize=11,
    )
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", alpha=0.3)
    ax.legend(frameon=False, loc="lower left")
    FIGURE.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIGURE, dpi=150)


if __name__ == "__main__":
    main()
