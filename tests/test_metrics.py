import numpy as np
import pandas as pd
import pytest

from reuma.evaluate.metrics import FinalTestYear, same_as_last_week, score


def hours(start, periods, values=None):
    index = pd.date_range(start, periods=periods, freq="h", tz="Europe/Athens").tz_convert("UTC")
    return pd.Series(range(periods) if values is None else values, index=index, dtype=float)


def test_known_scores():
    actual = hours("2025-01-01", 2, [100, 200])
    result = score(actual, hours("2025-01-01", 2, [110, 180]))
    assert result["MAE"] == 15
    assert result["RMSE"] == pytest.approx(np.sqrt(250))
    assert result["MAPE"] == pytest.approx(10)
    assert result["bias"] == -5  # negative: forecast too low
    assert result["hours"] == 2


def test_missing_or_mismatched_hours_are_refused():
    actual = hours("2025-01-01", 2, [100, 200])
    with pytest.raises(ValueError):
        score(actual, actual.iloc[:1])
    with pytest.raises(ValueError):
        score(actual, actual.where(actual > 100))


def test_2026_is_refused_by_athens_date():
    assert score(hours("2025-12-31 23:00", 1, [1]), hours("2025-12-31 23:00", 1, [1]))
    for start in ("2026-01-01 00:00", "2026-06-01"):  # the first is still 2025 in UTC
        with pytest.raises(FinalTestYear):
            score(hours(start, 1, [1]), hours(start, 1, [1]))


def test_live_days_in_2027_can_be_scored():
    assert score(hours("2027-01-01", 24, [5.0] * 24), hours("2027-01-01", 24, [5.0] * 24))


def test_last_week_uses_the_same_local_hour_across_clock_changes():
    demand = hours("2025-03-17", 24 * 28)
    last_week = same_as_last_week(demand)
    target = pd.Timestamp("2025-04-01 12:00", tz="Europe/Athens")
    source = pd.Timestamp("2025-03-25 12:00", tz="Europe/Athens")
    assert last_week[target] == demand[source]
    # 03:00 did not exist on 30 March, so there is nothing to copy a week later
    assert np.isnan(last_week[pd.Timestamp("2025-04-06 03:00", tz="Europe/Athens")])


def test_repeated_autumn_hour_copies_the_same_source_hour():
    demand = hours("2025-10-13", 24 * 21)
    last_week = same_as_last_week(demand)
    source = demand[pd.Timestamp("2025-10-19 03:00", tz="Europe/Athens")]
    assert last_week[pd.Timestamp("2025-10-26T00:00Z")] == source
    assert last_week[pd.Timestamp("2025-10-26T01:00Z")] == source
