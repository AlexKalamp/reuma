"""Model inputs for one target day, using only what was known when the forecast is made.

A forecast for day D+1 is made on the morning of day D. It may use demand up to 06:00 Athens on
day D, and the weather run started at 12:00 UTC on day D-1. Later demand is cut off before any
input is calculated, so no input can see it.
"""

from collections.abc import Mapping
from datetime import date, datetime, timedelta
from functools import lru_cache

import holidays
import numpy as np
import pandas as pd
from dateutil.easter import EASTER_ORTHODOX, easter

from reuma.days import ATHENS, day_hours
from reuma.weather import run_for

CUTOFF_HOUR = 6
HISTORY_DAYS = 9  # days of demand before the target that the inputs reach back to
MAX_GAP = 2  # hours
HEATING_BELOW, COOLING_ABOVE = 16.0, 22.0  # °C
EASTER_WINDOW = 10  # days; beyond this Easter is treated as far away


class CutoffError(ValueError):
    """An input is newer than the forecast is allowed to use."""


class InputGap(ValueError):
    """Demand needed as an input is missing."""


def cutoff(target: date) -> pd.Timestamp:
    """Demand must have ended by this moment: 06:00 Athens on the day before the target."""
    day = pd.Timestamp(target - timedelta(days=1))
    return (day + pd.Timedelta(hours=CUTOFF_HOUR)).tz_localize(ATHENS).tz_convert("UTC")


def day_table(
    target: date,
    demand: pd.Series,
    weather: Mapping[date, pd.DataFrame],
    *,
    morning: bool = True,
) -> pd.DataFrame:
    """One row per hour of the target day.

    `demand` is hourly MW indexed by UTC start of hour. `weather` maps a target day to the
    national forecast that was available for it. With `morning=False` nothing from day D is used.
    """
    limit = cutoff(target) if morning else day_hours(target - timedelta(days=1))[0]
    known, filled = _known_demand(target, demand, limit)
    hours = day_hours(target)
    local = hours.tz_convert(ATHENS)

    table = pd.DataFrame(index=hours)
    table["hour"] = local.hour
    _add_calendar(table, target, local)
    _add_demand(table, target, local, known)
    if morning:
        _add_morning(table, target, known)
    _add_weather(table, target, local, weather)
    if table.isna().any(axis=None):
        raise InputGap(f"{target}: inputs are missing")

    table.attrs = {
        "newest_demand_end": known.index[-1] + pd.Timedelta(hours=1),
        "weather_run": run_for(target),
        "filled_hours": filled,
    }
    if table.attrs["newest_demand_end"] > cutoff(target):
        raise CutoffError(f"{target}: demand after the cutoff reached the inputs")
    return table


def _known_demand(target: date, demand: pd.Series, limit: pd.Timestamp) -> tuple[pd.Series, int]:
    first = day_hours(target - timedelta(days=HISTORY_DAYS))[0]
    needed = pd.date_range(first, limit, freq="h", inclusive="left")
    known = demand[demand.index < limit].reindex(needed)
    missing = known.isna()
    run_length = missing.groupby((~missing).cumsum()).sum().max()
    if run_length > MAX_GAP or missing.iloc[0] or missing.iloc[-1]:
        raise InputGap(f"{target}: demand has a gap of {run_length} hours before {limit}")
    return known.interpolate(), int(missing.sum())


@lru_cache
def _greek_holidays(year: int) -> frozenset[date]:
    return frozenset(holidays.country_holidays("GR", years=year))


def is_holiday(day: date) -> bool:
    return day in _greek_holidays(day.year)


def is_day_off(day: date) -> bool:
    return day.weekday() >= 5 or is_holiday(day)


def _add_calendar(table: pd.DataFrame, target: date, local: pd.DatetimeIndex) -> None:
    one = timedelta(days=1)
    from_easter = (target - easter(target.year, EASTER_ORTHODOX)).days
    angle = 2 * np.pi * (target.timetuple().tm_yday - 1) / 365.25
    table["weekday"] = target.weekday()
    table["month"] = target.month
    table["year_sin"], table["year_cos"] = np.sin(angle), np.cos(angle)
    table["holiday"] = int(is_holiday(target))
    table["before_holiday"] = int(is_holiday(target + one))
    table["after_holiday"] = int(is_holiday(target - one))
    table["easter_days"] = int(np.clip(from_easter, -EASTER_WINDOW, EASTER_WINDOW))
    table["day_off"] = int(is_day_off(target))
    # A lag taken on a day off says little about a working day, and the other way round.
    table["day_off_2d"] = int(is_day_off(target - 2 * one))
    table["day_off_7d"] = int(is_day_off(target - 7 * one))


def _same_clock_time(local: pd.DatetimeIndex, days_back: int) -> pd.DatetimeIndex:
    """The same Athens clock time some days earlier. An hour skipped in spring moves forward."""
    earlier = local.tz_localize(None) - pd.Timedelta(days=days_back)
    return earlier.tz_localize(
        ATHENS, nonexistent="shift_forward", ambiguous=np.ones(len(local), dtype=bool)
    ).tz_convert("UTC")


def _day_mean(target: date, days_back: int, known: pd.Series) -> float:
    return known.reindex(day_hours(target - timedelta(days=days_back))).mean(skipna=False)


def _add_demand(
    table: pd.DataFrame, target: date, local: pd.DatetimeIndex, known: pd.Series
) -> None:
    for days in (2, 7):
        table[f"demand_{days}d"] = known.reindex(_same_clock_time(local, days)).to_numpy()
    means = [_day_mean(target, days, known) for days in range(2, 9)]
    table["mean_2d"] = means[0]
    table["mean_week"] = np.mean(means)
    week = [known.reindex(_same_clock_time(local, days)).to_numpy() for days in range(2, 9)]
    table["hour_mean_week"] = np.mean(week, axis=0)


def _add_morning(table: pd.DataFrame, target: date, known: pd.Series) -> None:
    """Midnight to 06:00 on the day the forecast is made, and its change from earlier days."""

    def morning(days_back: int) -> float:
        day = day_hours(target - timedelta(days=days_back))
        early = day[day.tz_convert(ATHENS).hour < CUTOFF_HOUR]
        return known.reindex(early).mean(skipna=False)

    table["morning_mean"] = morning(1)
    table["morning_change_1d"] = morning(1) - morning(2)
    table["morning_change_7d"] = morning(1) - morning(8)


def _add_weather(
    table: pd.DataFrame, target: date, local: pd.DatetimeIndex, weather: Mapping[date, pd.DataFrame]
) -> None:
    now = _forecast_for(target, weather)
    temperature = now["temperature_2m"].reindex(table.index)
    table["temperature"] = temperature
    table["humidity"] = now["relative_humidity_2m"].reindex(table.index)
    table["cloud"] = now["cloud_cover"].reindex(table.index)
    table["wind"] = now["wind_speed_10m"].reindex(table.index)
    table["heating"] = (HEATING_BELOW - temperature).clip(lower=0)
    table["cooling"] = (temperature - COOLING_ABOVE).clip(lower=0)
    table["temperature_day"] = temperature.mean()
    table["cloud_day"] = table["cloud"].mean()
    # How much warmer than the days the demand lags come from, using the older forecasts for them.
    for days in (2, 7):
        then = _forecast_for(target - timedelta(days=days), weather)["temperature_2m"]
        earlier = then.reindex(_same_clock_time(local, days)).to_numpy()
        table[f"warmer_than_{days}d"] = temperature.to_numpy() - earlier


def _forecast_for(day: date, weather: Mapping[date, pd.DataFrame]) -> pd.DataFrame:
    if day not in weather:
        raise InputGap(f"no weather forecast for {day}")
    frame = weather[day]
    run: datetime = frame.attrs.get("run", run_for(day))
    if run > run_for(day):
        raise CutoffError(f"weather for {day} comes from a run started at {run}")
    return frame
