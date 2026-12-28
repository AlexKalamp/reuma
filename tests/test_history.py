from datetime import date

import pandas as pd
import pytest

from reuma.days import day_hours
from reuma.history import add_demand, add_weather, read_demand, read_weather


def demand(first, last):
    index = pd.date_range(day_hours(first)[0], day_hours(last)[-1], freq="h")
    return pd.Series(range(5000, 5000 + len(index)), index=index, dtype=float)


def weather(target, value=1.0):
    columns = ["temperature_2m", "relative_humidity_2m", "cloud_cover", "wind_speed_10m"]
    return pd.DataFrame(value, index=day_hours(target), columns=columns)


def test_complete_days_are_added_and_old_values_never_change(tmp_path):
    first = demand(date(2025, 3, 28), date(2025, 3, 30))
    add_demand(tmp_path, first, last_day=date(2025, 3, 30), today=date(2025, 4, 1))
    before = read_demand(tmp_path)
    pd.testing.assert_series_equal(
        before, first, check_names=False, check_freq=False, check_index_type=False
    )
    revised = demand(date(2025, 3, 28), date(2025, 3, 31)) + 77
    add_demand(tmp_path, revised, last_day=date(2025, 3, 31), today=date(2025, 4, 2))
    after = read_demand(tmp_path)
    pd.testing.assert_series_equal(after.iloc[: len(before)], before)
    assert len(after) == len(before) + 24


def test_a_new_incomplete_day_waits_and_an_old_one_is_kept_with_its_gap(tmp_path):
    values = demand(date(2025, 5, 1), date(2025, 5, 3))
    values = values.drop(day_hours(date(2025, 5, 2))[5])
    add_demand(tmp_path, values, last_day=date(2025, 5, 3), today=date(2025, 5, 5))
    assert len(read_demand(tmp_path)) == 24  # stops before the incomplete day
    add_demand(tmp_path, values, last_day=date(2025, 5, 3), today=date(2025, 5, 20))
    stored = read_demand(tmp_path)
    assert len(stored) == 72
    assert stored.isna().sum() == 1


def test_weather_is_added_once_per_target(tmp_path):
    target = date(2025, 10, 26)
    add_weather(tmp_path, {target: weather(target)})
    add_weather(tmp_path, {target: weather(target, 9.0)})
    stored = read_weather(tmp_path)
    assert list(stored) == [target]
    assert len(stored[target]) == 25
    assert stored[target].eq(1.0).all(axis=None)


def test_weather_must_cover_the_day(tmp_path):
    with pytest.raises(ValueError):
        add_weather(tmp_path, {date(2025, 5, 1): weather(date(2025, 5, 2))})
