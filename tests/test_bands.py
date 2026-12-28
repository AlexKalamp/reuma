import numpy as np
import pandas as pd
import pytest

from reuma.evaluate.bands import past_error_band


def series(days, start="2025-01-01", seed=0):
    index = pd.date_range(start, periods=24 * days, freq="h", tz="Europe/Athens").tz_convert("UTC")
    noise = np.random.default_rng(seed).normal(0, 100, len(index))
    return pd.Series(5000.0, index=index), pd.Series(5000.0 + noise, index=index)


def test_band_covers_about_eighty_percent_of_ordinary_errors():
    forecast, actual = series(300)
    band = past_error_band(forecast, actual, days=90).dropna()
    inside = actual.reindex(band.index).between(band["low"], band["high"]).mean()
    assert inside == pytest.approx(0.80, abs=0.03)


def test_band_ignores_errors_not_yet_known_when_the_forecast_is_made():
    forecast, actual = series(120)
    target = pd.Timestamp("2025-04-20", tz="Europe/Athens")
    changed = actual.copy()
    # Made on 19 April, when 18 April is the last complete day.
    changed[changed.index >= pd.Timestamp("2025-04-19", tz="Europe/Athens")] = 1e6
    day = slice(target, target + pd.Timedelta("23h"))
    pd.testing.assert_frame_equal(
        past_error_band(forecast, actual, days=60).loc[day],
        past_error_band(forecast, changed, days=60).loc[day],
    )


def test_no_band_without_enough_history():
    forecast, actual = series(40)
    assert past_error_band(forecast, actual, days=90).isna().all(axis=None)
