"""Demand and weather kept for training. Days are added; stored values never change.

Demand is stored as it stood shortly after each day ended. Weather is the national average of the
run that a forecast for that day would have used.
"""

from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from reuma.days import ATHENS, day_hours
from reuma.sources.open_meteo import VARIABLES

DEMAND, WEATHER = "demand.csv", "weather.csv"
WAIT_DAYS = 7  # an incomplete day may still be completed by ENTSO-E within this time


def read_demand(folder: Path) -> pd.Series:
    """Hourly MW by UTC start of hour. Hours that were never published are empty."""
    path = folder / DEMAND
    if not path.exists():
        return pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC", name="time"), name="mw")
    frame = pd.read_csv(path)
    return pd.Series(
        frame["mw"].to_numpy(dtype=float),
        index=pd.DatetimeIndex(pd.to_datetime(frame["time"], utc=True), name="time"),
        name="mw",
    )


def add_demand(folder: Path, demand: pd.Series, *, last_day: date, today: date) -> int:
    """Append days up to `last_day`. Stops at a recent incomplete day, which may be completed."""
    stored = read_demand(folder)
    if stored.empty:
        day = demand.index[0].tz_convert(ATHENS).date()
    else:
        day = stored.index[-1].tz_convert(ATHENS).date() + timedelta(days=1)
    added = []
    while day <= last_day:
        values = demand.reindex(day_hours(day))
        if values.isna().any() and (today - day).days <= WAIT_DAYS:
            break
        added.append(values)
        day += timedelta(days=1)
    if added:
        _append(folder / DEMAND, pd.concat(added).rename("mw").rename_axis("time").to_frame())
    return len(added)


def read_weather(folder: Path) -> dict[date, pd.DataFrame]:
    path = folder / WEATHER
    if not path.exists():
        return {}
    frame = pd.read_csv(path)
    frame["time"] = pd.to_datetime(frame["time"], utc=True)
    groups = frame.set_index("time").groupby("target")
    return {date.fromisoformat(day): rows[list(VARIABLES)] for day, rows in groups}


def add_weather(folder: Path, weather: dict[date, pd.DataFrame]) -> None:
    """Append target days that are not stored yet."""
    stored = read_weather(folder)
    tables = []
    for target in sorted(set(weather) - set(stored)):
        frame = weather[target]
        if not frame.index.equals(day_hours(target)) or frame.isna().any(axis=None):
            raise ValueError(f"weather does not cover {target}")
        table = frame[list(VARIABLES)].round(3).rename_axis("time")
        table.insert(0, "target", str(target))
        tables.append(table)
    if tables:
        _append(folder / WEATHER, pd.concat(tables))


def _append(path: Path, table: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    table = table.copy()
    table.index = table.index.strftime("%Y-%m-%dT%H:%MZ")
    table.to_csv(path, mode="a", header=not path.exists())
