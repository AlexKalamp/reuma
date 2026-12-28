from datetime import UTC, date, datetime

import pandas as pd
import pytest

from reuma.days import ATHENS, day_hours
from reuma.sources.open_meteo import CITIES, VARIABLES
from reuma.weather import for_target, national, run_for


def frame(start, hours):
    times = pd.date_range(start, periods=hours, freq="h", tz="UTC", name="time")
    one = pd.DataFrame(dict.fromkeys(VARIABLES, 1.0), index=times)
    return pd.concat({c: one * (i + 1) for i, c in enumerate(CITIES)}, names=["city", "time"])


def test_run_is_noon_utc_two_days_before_the_target_and_public_before_the_deadline():
    assert run_for(date(2025, 7, 10)) == datetime(2025, 7, 8, 12, tzinfo=UTC)
    deadline = pd.Timestamp("2025-07-09 11:00", tz=ATHENS)
    assert deadline - run_for(date(2025, 7, 10)) > pd.Timedelta(hours=18)


def test_national_average_uses_all_weights():
    result = national(frame("2025-07-08", 3))
    assert 1 < result.iloc[0, 0] < 5
    with pytest.raises(ValueError, match="city"):
        national(frame("2025-07-08", 3).drop("athens", level="city"))


@pytest.mark.parametrize("target", [date(2025, 7, 10), date(2025, 10, 26), date(2025, 3, 30)])
def test_one_run_covers_the_whole_target_day(tmp_path, target):
    run = run_for(target)
    frame(run.date(), 72).to_csv(tmp_path / f"{run:%Y%m%dT%H}.csv")
    result = for_target(target, tmp_path)
    assert result.index.equals(day_hours(target))
    assert result.attrs["run"] == run


def test_a_run_that_stops_early_is_refused(tmp_path):
    run = run_for(date(2025, 7, 10))
    frame(run.date(), 60).to_csv(tmp_path / f"{run:%Y%m%dT%H}.csv")
    with pytest.raises(ValueError, match="whole day"):
        for_target(date(2025, 7, 10), tmp_path)
