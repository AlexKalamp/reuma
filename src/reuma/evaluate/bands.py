"""Likely range around a forecast, taken from the model's own recent mistakes."""

from datetime import timedelta

import pandas as pd

from reuma.days import ATHENS


def past_error_band(
    forecast: pd.Series,
    actual: pd.Series,
    *,
    days: int = 90,
    low: float = 0.1,
    high: float = 0.9,
) -> pd.DataFrame:
    """10th to 90th percentile band for each hour, from errors at that clock hour.

    Only genuine forecasts of the last `days` days are used, ending two days before the target:
    the last day that is complete when the forecast is made. Without that history there is no band.
    """
    local = forecast.index.tz_convert(ATHENS)
    errors = pd.Series((actual.reindex(forecast.index) - forecast).to_numpy())
    # One row per day, one column per clock hour. The repeated autumn hour is averaged.
    table = errors.groupby([local.date, local.hour]).mean().unstack()
    table = table.reindex(pd.date_range(local.date.min(), local.date.max()).date)
    rolling = table.rolling(days, min_periods=int(days * 0.9))
    bounds = {}
    for name, level in (("low", low), ("high", high)):
        known = rolling.quantile(level)
        known.index = [day + timedelta(days=2) for day in known.index]
        lookup = known.stack()
        wanted = pd.MultiIndex.from_arrays([local.date, local.hour])
        bounds[name] = forecast + lookup.reindex(wanted).to_numpy()
    return pd.DataFrame(bounds)
