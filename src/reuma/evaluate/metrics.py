"""Error measures, and the simplest forecast to beat."""

import numpy as np
import pandas as pd

from reuma.days import ATHENS

FINAL_TEST_YEAR = 2026


class FinalTestYear(ValueError):
    """2026 is kept for one final test and must not be scored before then."""


def score(actual: pd.Series, forecast: pd.Series) -> dict[str, float]:
    """MAE, RMSE and bias in MW, MAPE in percent. Bias is forecast minus actual."""
    if not actual.index.equals(forecast.index) or actual.empty:
        raise ValueError("actual and forecast must cover the same hours")
    if actual.isna().any() or forecast.isna().any():
        raise ValueError("missing values must be removed before scoring")
    if (actual.index.tz_convert(ATHENS).year >= FINAL_TEST_YEAR).any():
        raise FinalTestYear("2026 is reserved for the final test")
    error = forecast - actual
    return {
        "MAE": error.abs().mean(),
        "RMSE": float(np.sqrt((error**2).mean())),
        "MAPE": (error.abs() / actual).mean() * 100,
        "bias": error.mean(),
        "hours": len(error),
    }


def same_as_last_week(demand: pd.Series) -> pd.Series:
    """Demand at the same Athens clock time seven days earlier."""
    local = demand.index.tz_convert(ATHENS).tz_localize(None) - pd.Timedelta(days=7)
    first_of_repeated = np.ones(len(local), dtype=bool)
    source = local.tz_localize(ATHENS, nonexistent="NaT", ambiguous=first_of_repeated)
    return pd.Series(demand.reindex(source.tz_convert("UTC")).to_numpy(), index=demand.index)
