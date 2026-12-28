from datetime import date

import numpy as np
import pandas as pd
import pytest

from reuma.evaluate.backtest import rolling, training_days
from reuma.evaluate.metrics import FinalTestYear
from reuma.features import cutoff


def rows(first, last):
    index = pd.date_range(first, pd.Timestamp(last) + pd.Timedelta("23h"), freq="h", tz="UTC")
    frame = pd.DataFrame({"hour": index.hour, "actual": 100.0 + index.hour}, index=index)
    frame["target"] = index.date
    return frame


class Recorder:
    """Remembers what it was trained on and predicts the mean."""

    seen = []

    def fit(self, inputs, actual):
        Recorder.seen.append((inputs, actual))
        self.mean = actual.mean()
        return self

    def predict(self, inputs):
        assert "actual" not in inputs
        return pd.Series(self.mean, index=inputs.index)


def test_training_stops_before_demand_that_was_not_known_yet():
    # The first forecast of March is made on 28 February, when that day is not over.
    assert training_days(date(2025, 3, 1)) == date(2025, 2, 27)
    last_hour = pd.Timestamp("2025-02-28 00:00", tz="Europe/Athens")
    assert last_hour <= cutoff(date(2025, 3, 1))


def test_each_month_is_trained_on_the_past_only():
    Recorder.seen = []
    result = rolling(rows("2024-12-01", "2025-03-31"), Recorder, 2025)
    assert len(Recorder.seen) == 3
    for (inputs, _), month in zip(Recorder.seen, (1, 2, 3), strict=True):
        assert max(inputs.index.date) <= training_days(date(2025, month, 1))
        assert "target" not in inputs and "actual" not in inputs
    assert result.index[0].date() == date(2025, 1, 1)
    assert len(result) == 90 * 24


def test_future_actuals_do_not_change_earlier_forecasts():
    data = rows("2024-12-01", "2025-03-31")
    changed = data.copy()
    changed.loc["2025-02-28":, "actual"] = 1e6
    a, b = rolling(data, Recorder, 2025), rolling(changed, Recorder, 2025)
    pd.testing.assert_series_equal(a, b)


def test_rows_without_actuals_are_not_trained_on():
    data = rows("2024-12-01", "2025-01-31")
    data.iloc[5, data.columns.get_loc("actual")] = np.nan
    Recorder.seen = []
    rolling(data, Recorder, 2025)
    assert not Recorder.seen[0][1].isna().any()


def test_2026_cannot_be_backtested():
    with pytest.raises(FinalTestYear):
        rolling(rows("2025-12-01", "2026-01-31"), Recorder, 2026)
