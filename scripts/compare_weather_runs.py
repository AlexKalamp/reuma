"""How much accuracy is lost by using an older weather run for tomorrow's forecast?

Compares runs with the 00 UTC run of the target day, which stands in for the truth. It is itself a
forecast, so only the differences between runs matter. Sample: every 10th day, Sep 2024-Dec 2025.
"""

from datetime import UTC, date, datetime, timedelta

import pandas as pd
import requests

from reuma.days import day_hours
from reuma.sources.open_meteo import VARIABLES, fetch_run
from reuma.weights import city_weights


def national(run: datetime, hours: pd.DatetimeIndex, session: requests.Session) -> pd.DataFrame:
    frame = fetch_run(run, days=4, session=session)
    return sum(frame.loc[city].reindex(hours) * w for city, w in city_weights().items())


def errors(target: date, session: requests.Session) -> dict:
    midnight = datetime(target.year, target.month, target.day, tzinfo=UTC)
    hours = day_hours(target)
    hours = hours[hours >= midnight]
    truth = national(midnight, hours, session)
    row = {}
    for label, hours_before in (("12 UTC", 36), ("18 UTC", 30), ("00 UTC", 24)):
        forecast = national(midnight - timedelta(hours=hours_before), hours, session)
        for variable in VARIABLES:
            row[(label, variable)] = (forecast[variable] - truth[variable]).abs().mean()
    return row


if __name__ == "__main__":
    targets = pd.date_range("2024-09-02", "2025-12-29", freq="10D")
    with requests.Session() as http:
        table = pd.DataFrame([errors(day.date(), http) for day in targets])
    table.columns = pd.MultiIndex.from_tuples(table.columns)
    print(len(table), "days; mean absolute difference")
    print(table.mean().unstack().round(2).to_string())
