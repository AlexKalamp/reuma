"""ENTSO-E Transparency Platform: Greek demand, its official forecast, and wind and solar.

The token travels in the request URL, so every error message is cleaned before it is raised.
"""

import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from datetime import UTC, datetime

import pandas as pd
import requests

from reuma.sources import SourceError

URL = "https://web-api.tp.entsoe.eu/api"
GREECE = "10YGR-HTSO-----Y"
DATASETS = {
    "load": {"documentType": "A65", "processType": "A16", "outBiddingZone_Domain": GREECE},
    "load_forecast": {"documentType": "A65", "processType": "A01", "outBiddingZone_Domain": GREECE},
    "wind_solar_forecast": {"documentType": "A69", "processType": "A01", "in_Domain": GREECE},
}
MINUTES = {"PT15M": 15, "PT30M": 30, "PT60M": 60}
SOURCE_TYPES = {None: "load", "B16": "solar", "B18": "wind_offshore", "B19": "wind_onshore"}
RETRY = {429, 500, 502, 503, 504}
ATTEMPTS = 4


class NoData(SourceError):
    """ENTSO-E holds nothing for this period."""


def fetch(
    dataset: str,
    start: datetime,
    end: datetime,
    *,
    token: str,
    session: requests.Session | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> str:
    """The XML reply for one dataset and UTC period (at most one year)."""
    if not token:
        raise SourceError("ENTSOE_API_TOKEN is not set")
    params = {
        **DATASETS[dataset],
        "periodStart": start.astimezone(UTC).strftime("%Y%m%d%H%M"),
        "periodEnd": end.astimezone(UTC).strftime("%Y%m%d%H%M"),
        "securityToken": token,
    }
    session = session or requests.Session()
    problem = ""
    for attempt in range(ATTEMPTS):
        if attempt:
            sleep(5.0 * 2**attempt)
        try:
            response = session.get(URL, params=params, timeout=90)
        except requests.RequestException as error:
            problem = type(error).__name__  # the message itself contains the URL
            continue
        text = response.content.decode("utf-8", errors="replace")
        if response.status_code == 200 and "<TimeSeries>" in text:
            return text
        problem = f"{response.status_code} {_reason(text)}".replace(token, "[token]")
        if "No matching data" in problem:
            raise NoData(f"ENTSO-E {dataset} from {start:%Y-%m-%d}: {problem}")
        if response.status_code not in RETRY:
            break
    raise SourceError(f"ENTSO-E {dataset} from {start:%Y-%m-%d} failed: {problem}")


def parse(xml: str) -> pd.DataFrame:
    """Values at their original resolution: time (UTC), minutes, mw, series."""
    rows = []
    for series in ET.fromstring(xml).iterfind("{*}TimeSeries"):
        unit = series.findtext("{*}quantity_Measure_Unit.name")
        curve = series.findtext("{*}curveType")
        source_type = series.findtext("{*}MktPSRType/{*}psrType")
        if unit != "MAW" or curve not in {"A01", "A03"} or source_type not in SOURCE_TYPES:
            raise SourceError(f"ENTSO-E sent unit {unit}, curve {curve}, type {source_type}")
        for period in series.iterfind("{*}Period"):
            for when, minutes, value in _values(period, repeats=curve == "A03"):
                rows.append((when, minutes, value, SOURCE_TYPES[source_type]))
    if not rows:
        raise SourceError("ENTSO-E sent no values")
    return pd.DataFrame(rows, columns=["time", "minutes", "mw", "series"])


def _values(period: ET.Element, *, repeats: bool):
    """Curve type A03 leaves out a value equal to the one before it; A01 lists them all."""
    start = pd.Timestamp(period.findtext("{*}timeInterval/{*}start"))
    end = pd.Timestamp(period.findtext("{*}timeInterval/{*}end"))
    resolution = period.findtext("{*}resolution")
    if resolution not in MINUTES:
        raise SourceError(f"ENTSO-E sent resolution {resolution}")
    minutes = MINUTES[resolution]
    points = {
        int(p.findtext("{*}position")): float(p.findtext("{*}quantity"))
        for p in period.iterfind("{*}Point")
    }
    count = int((end - start) / pd.Timedelta(minutes=minutes))
    if any(not 1 <= position <= count for position in points):
        raise SourceError(f"ENTSO-E sent a position outside the period starting {start}")
    if repeats and 1 not in points:
        raise SourceError(f"ENTSO-E left out the first value of the period starting {start}")
    value = None
    for position in range(1, count + 1):
        if position in points:
            value = points[position]
        elif not repeats:
            continue
        yield start + pd.Timedelta(minutes=minutes * (position - 1)), minutes, value


def _reason(text: str) -> str:
    try:
        return ET.fromstring(text).findtext(".//{*}Reason/{*}text") or ""
    except ET.ParseError:
        return "(unreadable reply)"
