"""List which ECMWF runs the archive holds, for every day from March 2024.

Checks one city: a run is stored whole, so it exists for all cities or none. Uses about 3,000
requests, inside Open-Meteo's free limits of 600 a minute, 5,000 an hour and 10,000 a day.
"""

import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

from reuma.sources.open_meteo import MODEL, URL, VARIABLES

OUT = Path("data/cache/weather_runs.csv")
PER_SECOND = 8


def state(run: pd.Timestamp) -> str:
    params = {
        "latitude": 37.98,
        "longitude": 23.73,
        "hourly": ",".join(VARIABLES),
        "models": MODEL,
        "forecast_days": 3,
        "timezone": "GMT",
        "run": run.strftime("%Y-%m-%dT%H:%M"),
    }
    for attempt in range(8):
        try:
            response = requests.get(URL, params=params, timeout=30)
        except requests.RequestException:
            time.sleep(2 + attempt)
            continue
        payload = response.json()
        if response.status_code == 200:
            hourly = payload["hourly"]
            whole = all(None not in hourly[v] and len(hourly[v]) == 72 for v in VARIABLES)
            return "ok" if whole else "partial"
        if "not available" in payload.get("reason", ""):
            return "missing"
        time.sleep(2 + 3 * attempt)
    return "unknown"


def main(last_day: str) -> None:
    days = pd.date_range("2024-03-14", last_day, tz="UTC")
    runs = [day + pd.Timedelta(hours=hour) for day in days for hour in (0, 12, 18)]
    states = []
    with ThreadPoolExecutor(2) as pool:
        for start in range(0, len(runs), PER_SECOND):
            began = time.monotonic()
            states += pool.map(state, runs[start : start + PER_SECOND])
            time.sleep(max(0.0, 1 - (time.monotonic() - began)))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"run": runs, "state": states}).to_csv(OUT, index=False)


if __name__ == "__main__":
    main(sys.argv[1])
