"""Forecasting models. Each has fit(inputs, actual) and predict(inputs), in MW."""

from typing import Self

import lightgbm
import pandas as pd
from sklearn.linear_model import Ridge as SkRidge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

SEED = 7
BASE = "hour_mean_week"


class Ridge:
    """Twenty-four linear models, one per hour of the day.

    Weather and habits act differently at noon and at night, and one straight line cannot do both.
    """

    def __init__(self, alpha: float = 1.0):
        self.alpha = alpha

    @staticmethod
    def _columns(inputs: pd.DataFrame) -> pd.DataFrame:
        """Weekday becomes seven yes/no columns, because Sunday is not "six times" Monday."""
        table = inputs.drop(columns=["hour", "weekday", "month"])
        for day in range(7):
            table[f"weekday_{day}"] = (inputs["weekday"] == day).astype(float)
        if "easter_days" in table:  # distance counts, not direction in time
            days = table.pop("easter_days")
            table["near_easter"] = (days.abs() <= 3).astype(float)
            table["around_easter"] = (days.abs() <= 8).astype(float)
        return table

    def fit(self, inputs: pd.DataFrame, actual: pd.Series) -> Self:
        table = self._columns(inputs)
        self.models = {}
        for hour, rows in table.groupby(inputs["hour"]):
            model = make_pipeline(StandardScaler(), SkRidge(alpha=self.alpha))
            self.models[hour] = model.fit(rows, actual.loc[rows.index])
        return self

    def predict(self, inputs: pd.DataFrame) -> pd.Series:
        parts = [
            pd.Series(self.models[hour].predict(rows), index=rows.index)
            for hour, rows in self._columns(inputs).groupby(inputs["hour"])
        ]
        return pd.concat(parts).sort_index()


class LightGBM:
    """Boosted decision trees that forecast the change from last week's average at that hour.

    Trees cannot predict a value beyond those they were trained on, so forecasting the change
    rather than the level copes better with new demand records.
    """

    def __init__(
        self,
        trees: int = 600,
        leaves: int = 15,
        rate: float = 0.03,
        min_rows: int = 100,
        objective: str = "regression",
        quantile: float | None = None,
        threads: int = 2,
    ):
        settings = {"objective": objective}
        if quantile is not None:
            settings = {"objective": "quantile", "alpha": quantile}
        self.model = lightgbm.LGBMRegressor(
            n_estimators=trees,
            num_leaves=leaves,
            learning_rate=rate,
            min_child_samples=min_rows,
            colsample_bytree=0.7,
            subsample=0.8,
            subsample_freq=1,
            random_state=SEED,
            deterministic=True,
            force_col_wise=True,
            n_jobs=threads,
            verbose=-1,
            **settings,
        )

    def fit(self, inputs: pd.DataFrame, actual: pd.Series) -> Self:
        self.model.fit(inputs, actual - inputs[BASE])
        return self

    def predict(self, inputs: pd.DataFrame) -> pd.Series:
        return pd.Series(self.model.predict(inputs), index=inputs.index) + inputs[BASE]


class Blend:
    """Plain average of the ridge and LightGBM forecasts. Their mistakes partly cancel out."""

    def __init__(self):
        self.parts = [Ridge(), LightGBM()]

    def fit(self, inputs: pd.DataFrame, actual: pd.Series) -> Self:
        for model in self.parts:
            model.fit(inputs, actual)
        return self

    def predict(self, inputs: pd.DataFrame) -> pd.Series:
        return sum(model.predict(inputs) for model in self.parts) / len(self.parts)
