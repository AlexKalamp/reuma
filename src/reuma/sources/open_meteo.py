"""Individual ECMWF weather runs from Open-Meteo's Single Runs API.

A run is identified by its start time, not by when it became public. Callers must pick a run
that was already public before our deadline.

Weather data by Open-Meteo.com, CC BY 4.0. https://open-meteo.com/en/docs/single-runs-api
"""

import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pandas as pd
import requests

from reuma.sources import SourceError

URL = "https://single-runs-api.open-meteo.com/v1/forecast"
MODEL = "ecmwf_ifs"
VARIABLES = ("temperature_2m", "relative_humidity_2m", "cloud_cover", "wind_speed_10m")
CITIES = {
    "athens": (37.98, 23.73),
    "thessaloniki": (40.64, 22.94),
    "patras": (38.25, 21.73),
    "larissa": (39.64, 22.42),
    "heraklion": (35.34, 25.14),
}
ATTEMPTS = 5


class RunNotAvailable(SourceError):
    """The archive does not hold this run."""


def fetch_run(
    run: datetime,
    *,
    session: requests.Session | None = None,
    days: int = 3,
    sleep: Callable[[float], None] = time.sleep,
) -> pd.DataFrame:
    """Hourly forecast from one run, indexed by city and UTC time."""
    if run.utcoffset() != timedelta(0):
        raise ValueError("run must be a UTC time")
    params = {
        "latitude": ",".join(str(lat) for lat, _ in CITIES.values()),
        "longitude": ",".join(str(lon) for _, lon in CITIES.values()),
        "hourly": ",".join(VARIABLES),
        "models": MODEL,
        "forecast_days": days,
        "timezone": "GMT",
        "run": run.strftime("%Y-%m-%dT%H:%M"),
    }
    payload = _get(session or requests.Session(), params, sleep)
    return _parse(payload, params["run"])


def _get(session, params: dict, sleep: Callable[[float], None]):
    for attempt in range(ATTEMPTS):
        response = session.get(URL, params=params, timeout=30)
        if response.status_code != 429:
            break
        if attempt < ATTEMPTS - 1:
            sleep(5.0 * 2**attempt)  # the free limit resets every minute
    payload = response.json()
    if response.status_code == 200:
        return payload
    reason = payload.get("reason", "") if isinstance(payload, dict) else ""
    if "not available" in reason:
        raise RunNotAvailable(f"{params['run']}: {reason}")
    raise SourceError(f"Open-Meteo returned {response.status_code} for {params['run']}: {reason}")


def _parse(payload, run: str) -> pd.DataFrame:
    if not isinstance(payload, list) or len(payload) != len(CITIES):
        raise SourceError(f"Open-Meteo run {run}: expected {len(CITIES)} cities")
    frames = {}
    for city, block in zip(CITIES, payload, strict=True):
        hourly = block["hourly"]
        index = pd.DatetimeIndex(hourly["time"], tz=UTC, name="time")
        frames[city] = pd.DataFrame({v: hourly[v] for v in VARIABLES}, index=index, dtype=float)
    frame = pd.concat(frames, names=["city", "time"])
    if frame.isna().any(axis=None):
        raise SourceError(f"Open-Meteo run {run} has missing values")
    return frame
