"""Rolling backtest: train on everything before a month, forecast that month, move on."""

from collections.abc import Callable
from datetime import date, timedelta

import pandas as pd

from reuma.evaluate.metrics import FINAL_TEST_YEAR, FinalTestYear

NOT_INPUTS = ["actual", "target"]


def training_days(first_target: date) -> date:
    """Last day whose demand is fully known when the forecast for `first_target` is made.

    That forecast is made the morning before, so the day before that is the last complete one.
    """
    return first_target - timedelta(days=2)


def rolling(rows: pd.DataFrame, make_model: Callable, year: int, first_month: int = 1) -> pd.Series:
    """Forecasts for every target day of `year`, from a model retrained each month.

    `rows` holds the model inputs plus `target` (the Athens day) and `actual`.
    """
    if year == FINAL_TEST_YEAR:
        raise FinalTestYear("2026 is reserved for the final test")
    forecasts = []
    for month in range(first_month, 13):
        in_month = rows["target"].map(lambda day, m=month: (day.year, day.month) == (year, m))
        if not in_month.any():
            continue
        past = rows[rows["target"] <= training_days(date(year, month, 1))].dropna(subset="actual")
        model = make_model().fit(past.drop(columns=NOT_INPUTS), past["actual"])
        forecasts.append(model.predict(rows[in_month].drop(columns=NOT_INPUTS)))
    return pd.concat(forecasts)
