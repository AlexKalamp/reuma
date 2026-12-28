"""The real data sources used by the daily jobs."""

from datetime import date, timedelta

import pandas as pd
import requests

from reuma.days import day_hours
from reuma.quality import to_hourly
from reuma.sources import entsoe, open_meteo
from reuma.weather import for_day, run_for


class LiveSources:
    def __init__(self, token: str):
        self._token = token
        self._session = requests.Session()

    def _entsoe(self, dataset: str, first: date, last: date) -> pd.DataFrame:
        hours = day_hours(first)[0], day_hours(last + timedelta(days=1))[0]
        return entsoe.parse(entsoe.fetch(dataset, *hours, token=self._token, session=self._session))

    def demand(self, first: date, last: date) -> pd.Series:
        """Hourly actual demand. Hours not published yet are missing."""
        hourly = to_hourly(self._entsoe("load", first, last))
        return hourly.reindex(
            pd.date_range(day_hours(first)[0], day_hours(last)[-1], freq="h", name="time")
        )

    def load_forecast(self, target: date) -> pd.Series:
        return to_hourly(self._entsoe("load_forecast", target, target))

    def wind_solar(self, target: date) -> pd.DataFrame:
        raw = self._entsoe("wind_solar_forecast", target, target)
        return pd.DataFrame({name: to_hourly(rows) for name, rows in raw.groupby("series")})

    def weather(self, target: date) -> pd.DataFrame:
        return for_day(open_meteo.fetch_run(run_for(target), session=self._session), target)
