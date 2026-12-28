from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from reuma.days import ATHENS, day_hours
from reuma.features import CutoffError, InputGap, cutoff, day_table
from reuma.weather import run_for

TARGET = date(2025, 7, 10)
FIRST = date(2025, 1, 1)


def demand_until(last: date, seed=0) -> pd.Series:
    start, end = day_hours(FIRST)[0], day_hours(last)[-1]
    index = pd.date_range(start, end, freq="h")
    noise = np.random.default_rng(seed).normal(0, 50, len(index))
    return pd.Series(5000 + 1000 * np.sin(np.arange(len(index)) / 24) + noise, index=index)


def weather_for(target: date) -> dict[date, pd.DataFrame]:
    table = {}
    for back in (0, 2, 7):
        day = target - timedelta(days=back)
        hours = day_hours(day)
        table[day] = pd.DataFrame(
            {
                "temperature_2m": 30.0 - back,
                "relative_humidity_2m": 50.0,
                "cloud_cover": 10.0,
                "wind_speed_10m": 12.0,
            },
            index=hours,
        )
    return table


def test_cutoff_is_six_in_athens_the_day_before():
    assert cutoff(date(2025, 7, 10)) == pd.Timestamp("2025-07-09 06:00", tz=ATHENS)
    assert cutoff(date(2025, 1, 10)) == pd.Timestamp("2025-01-09T04:00Z")


@pytest.mark.parametrize(
    "target", [TARGET, date(2025, 3, 30), date(2025, 3, 31), date(2025, 10, 26)]
)
def test_changing_anything_after_the_cutoff_changes_no_input(target):
    demand = demand_until(target + timedelta(days=3))
    changed = demand.copy()
    changed[changed.index >= cutoff(target)] = -99999.0
    before = day_table(target, demand, weather_for(target))
    after = day_table(target, changed, weather_for(target))
    pd.testing.assert_frame_equal(before, after)


def test_the_last_permitted_hour_is_really_used():
    demand = demand_until(TARGET)
    changed = demand.copy()
    changed[cutoff(TARGET) - pd.Timedelta(hours=1)] += 600
    before = day_table(TARGET, demand, weather_for(TARGET))
    after = day_table(TARGET, changed, weather_for(TARGET))
    assert (after["morning_mean"] - before["morning_mean"]).round(6).eq(100).all()


def test_newest_input_is_recorded_and_before_the_cutoff():
    table = day_table(TARGET, demand_until(TARGET), weather_for(TARGET))
    newest = table.attrs["newest_demand_end"]
    assert newest == cutoff(TARGET)
    assert table.attrs["weather_run"] == run_for(TARGET)
    deadline = pd.Timestamp(TARGET - timedelta(days=1)).tz_localize(ATHENS) + pd.Timedelta(hours=11)
    assert table.attrs["weather_run"] < deadline


def test_weather_from_a_later_run_is_refused():
    weather = weather_for(TARGET)
    weather[TARGET].attrs["run"] = run_for(TARGET + timedelta(days=1))
    with pytest.raises(CutoffError):
        day_table(TARGET, demand_until(TARGET), weather)


@pytest.mark.parametrize(
    ("day", "hours"), [(date(2025, 3, 30), 23), (date(2025, 10, 26), 25), (TARGET, 24)]
)
def test_clock_change_days_get_one_row_per_real_hour(day, hours):
    table = day_table(day, demand_until(day), weather_for(day))
    assert len(table) == hours
    assert table.index.equals(day_hours(day))
    assert not table.isna().any(axis=None)


def test_lags_use_the_same_clock_time():
    demand = demand_until(TARGET)
    table = day_table(TARGET, demand, weather_for(TARGET))
    noon = pd.Timestamp("2025-07-10 12:00", tz=ATHENS)
    assert table.loc[noon, "demand_2d"] == demand[pd.Timestamp("2025-07-08 12:00", tz=ATHENS)]
    assert table.loc[noon, "demand_7d"] == demand[pd.Timestamp("2025-07-03 12:00", tz=ATHENS)]


def test_short_gap_is_filled_and_flagged_but_a_long_one_stops():
    demand = demand_until(TARGET)
    gap = pd.date_range("2025-07-03 10:00", periods=3, freq="h", tz=ATHENS)
    short = demand.drop(gap[:2].tz_convert("UTC"))
    assert day_table(TARGET, short, weather_for(TARGET)).attrs["filled_hours"] == 2
    assert day_table(TARGET, demand, weather_for(TARGET)).attrs["filled_hours"] == 0
    with pytest.raises(InputGap):
        day_table(TARGET, demand.drop(gap.tz_convert("UTC")), weather_for(TARGET))


def test_missing_morning_stops_the_main_model_but_not_the_fallback():
    demand = demand_until(TARGET)
    late = demand[demand.index < cutoff(TARGET) - pd.Timedelta(hours=1)]
    with pytest.raises(InputGap):
        day_table(TARGET, late, weather_for(TARGET))
    yesterday = demand[demand.index < cutoff(TARGET) - pd.Timedelta(hours=6)]
    table = day_table(TARGET, yesterday, weather_for(TARGET), morning=False)
    assert not table.isna().any(axis=None)
    assert "morning_mean" not in table


def test_holidays_around_orthodox_easter():
    good_friday = date(2025, 4, 18)
    table = day_table(good_friday, demand_until(good_friday), weather_for(good_friday))
    assert table["holiday"].eq(1).all()
    assert table["easter_days"].eq(-2).all()
