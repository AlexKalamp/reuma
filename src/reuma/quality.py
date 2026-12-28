"""Checks on one series of values. Problems are reported or raised, never repaired."""

from datetime import date

import pandas as pd

from reuma.days import ATHENS, day_hours


def duplicates(raw: pd.DataFrame) -> pd.DataFrame:
    """Times that appear more than once, and whether their values disagree."""
    grouped = raw.groupby("time")["mw"].agg(["size", "nunique"])
    repeated = grouped[grouped["size"] > 1]
    return pd.DataFrame({"copies": repeated["size"], "conflict": repeated["nunique"] > 1})


def to_hourly(raw: pd.DataFrame) -> pd.Series:
    """Average to hourly MW. An hour that is not fully covered becomes missing."""
    if duplicates(raw)["conflict"].any():
        raise ValueError("the same time has different values")
    unique = raw.drop_duplicates(["time", "minutes", "mw"])
    hours = unique.groupby(unique["time"].dt.floor("h")).agg(
        minutes=("minutes", "sum"), mw=("mw", "mean")
    )
    if (hours["minutes"] > 60).any():
        raise ValueError("some hours are covered by more than 60 minutes of values")
    return hours["mw"].where(hours["minutes"] == 60).rename_axis("time")


def incomplete_days(hourly: pd.Series, first: date, last: date) -> pd.DataFrame:
    """Athens days in the range with at least one missing hour."""
    expected = pd.DatetimeIndex([])
    days = pd.date_range(first, last, freq="D")
    expected = day_hours(days[0].date())
    for day in days[1:]:
        expected = expected.append(day_hours(day.date()))
    present = hourly.reindex(expected).notna()
    by_day = present.groupby(expected.tz_convert(ATHENS).date)
    table = pd.DataFrame(
        {
            "expected": by_day.size(),
            "missing": (~present).groupby(expected.tz_convert(ATHENS).date).sum(),
        }
    )
    return table[table["missing"] > 0]
