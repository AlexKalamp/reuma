from datetime import date

import pandas as pd
import pytest

from reuma.days import day_hours
from reuma.quality import duplicates, incomplete_days, to_hourly


def raw(times, values, minutes=60):
    return pd.DataFrame({"time": times, "minutes": minutes, "mw": values, "series": "load"})


@pytest.mark.parametrize(
    ("day", "hours"), [(date(2025, 3, 30), 23), (date(2025, 10, 26), 25), (date(2025, 7, 1), 24)]
)
def test_clock_change_days_are_complete_and_a_missing_hour_is_found(day, hours):
    times = day_hours(day)
    assert len(times) == hours
    full = to_hourly(raw(times, range(hours)))
    assert incomplete_days(full, day, day).empty
    missing = incomplete_days(full.drop(times[4]), day, day)
    assert missing.loc[day, "missing"] == 1
    assert missing.loc[day, "expected"] == hours


def test_quarter_hours_average_to_hourly():
    times = pd.date_range("2025-01-01", periods=4, freq="15min", tz="UTC")
    assert to_hourly(raw(times, [10, 20, 30, 40], 15)).tolist() == [25]


def test_hour_with_a_missing_quarter_is_missing_not_averaged():
    times = pd.date_range("2025-01-01", periods=8, freq="15min", tz="UTC").delete(2)
    hourly = to_hourly(raw(times, [10] * 7, 15))
    assert hourly.isna().tolist() == [True, False]


def test_duplicates_are_reported_and_conflicts_stop_the_conversion():
    times = pd.DatetimeIndex(["2025-01-01T00:00Z", "2025-01-01T00:00Z", "2025-01-01T01:00Z"])
    same, different = raw(times, [5, 5, 6]), raw(times, [5, 9, 6])
    assert duplicates(same)["conflict"].tolist() == [False]
    assert duplicates(different)["conflict"].tolist() == [True]
    assert to_hourly(same).tolist() == [5, 6]
    with pytest.raises(ValueError, match="different values"):
        to_hourly(different)


def test_mixed_resolution_covering_the_same_hour_is_a_conflict():
    hour = pd.DatetimeIndex(["2025-01-01T00:00Z"])
    quarters = pd.date_range("2025-01-01", periods=4, freq="15min", tz="UTC")
    frame = pd.concat([raw(hour, [10]), raw(quarters, [10] * 4, 15)])
    with pytest.raises(ValueError, match="more than"):
        to_hourly(frame)
