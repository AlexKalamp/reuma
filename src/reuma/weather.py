"""The national weather forecast behind each target day.

For target day D+1 we use the run started at 12:00 UTC on day D-1. It is stored on disk, because
the free service limits how much can be downloaded.
"""

from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pandas as pd
import requests

from reuma.days import day_hours
from reuma.sources.open_meteo import CITIES, fetch_run
from reuma.weights import city_weights

FIRST_TARGET = date(2024, 3, 16)  # the archive starts with the runs of 14 March 2024


def run_for(target: date) -> datetime:
    """12:00 UTC on the day before the forecast is made, two days before the target."""
    day = target - timedelta(days=2)
    return datetime(day.year, day.month, day.day, 12, tzinfo=UTC)


def cache_run(run: datetime, folder: Path, session: requests.Session | None = None) -> Path:
    """Download one run unless it is already stored."""
    path = folder / f"{run:%Y%m%dT%H}.csv"
    if not path.exists():
        partial = path.with_suffix(".part")
        fetch_run(run, session=session).to_csv(partial)
        partial.rename(path)  # an interrupted download never looks finished
    return path


def national(run_frame: pd.DataFrame) -> pd.DataFrame:
    """Population-weighted average of the five cities, by UTC hour."""
    weights = city_weights()
    if set(run_frame.index.get_level_values("city")) != set(CITIES):
        raise ValueError("a city is missing from the weather run")
    return sum(run_frame.loc[city] * weight for city, weight in weights.items())


def for_target(target: date, folder: Path) -> pd.DataFrame:
    """National weather for every hour of the target day. Raises if any hour is missing."""
    path = folder / f"{run_for(target):%Y%m%dT%H}.csv"
    frame = pd.read_csv(path, index_col=["city", "time"])
    frame.index = frame.index.set_levels(pd.to_datetime(frame.index.levels[1], utc=True), level=1)
    return for_day(frame, target)


def for_day(run_frame: pd.DataFrame, target: date) -> pd.DataFrame:
    """National weather for the target day from its own run."""
    hours = national(run_frame).reindex(day_hours(target))
    if hours.isna().any(axis=None):
        raise ValueError(f"the weather run for {target} does not cover the whole day")
    hours.attrs["run"] = run_for(target)
    return hours
