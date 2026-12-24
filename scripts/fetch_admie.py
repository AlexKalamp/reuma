"""List every ADMIE day-ahead load forecast, and download a sample of load and forecast files.

Files go to data/raw/admie, which is not in git. The sample is every 8th day of 2023-2025, so it
covers all weekdays. 2026 is the final test year: its files are listed (name and publication
time) but never opened. Safe to stop and restart. Uses short date ranges because long ones
overload ADMIE's service.
"""

import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

LIST_URL = "https://www.admie.gr/getOperationMarketFilewRange"
FILE_URL = "https://www.admie.gr/sites/default/files/attached-files/type-file"
FORECAST = "ISP1DayAheadLoadForecast"
LOAD = "RealTimeSCADASystemLoad"
OUT = Path("data/raw/admie")
WORKERS = 1  # more than this and ADMIE starts dropping connections


def get(url: str, **params) -> requests.Response:
    for attempt in range(5):
        try:
            response = requests.get(url, params=params, timeout=60)
            if response.status_code == 200:
                return response
            error = f"HTTP {response.status_code}"
        except requests.RequestException as exc:
            error = type(exc).__name__
        time.sleep(5.0 * 2**attempt)
    raise RuntimeError(f"ADMIE failed: {error} for {url} {params}")


def list_week(start: pd.Timestamp) -> list[dict]:
    cached = OUT / "listing" / f"{FORECAST}_{start:%Y%m%d}.json"
    if not cached.exists():
        end = start + pd.Timedelta(days=6)
        reply = get(
            LIST_URL,
            dateStart=f"{start:%Y-%m-%d}",
            dateEnd=f"{end:%Y-%m-%d}",
            FileCategory=FORECAST,
        )
        cached.write_text(json.dumps(reply.json()))
    return json.loads(cached.read_text())


def sample_urls() -> list[str]:
    """Direct links. A file sits in the folder of the month it was published."""
    urls = []
    for day in pd.date_range("2023-01-01", "2025-12-31", freq="8D"):
        after, before = day + pd.Timedelta(days=1), day - pd.Timedelta(days=1)
        urls.append(f"{FILE_URL}/{after:%Y/%m}/{day:%Y%m%d}_{LOAD}_01.xls")
        urls.append(f"{FILE_URL}/{before:%Y/%m}/{day:%Y%m%d}_{FORECAST}_01.xlsx")
    return urls


def download(url: str) -> str | None:
    target = OUT / url.rsplit("/", 1)[-1]
    if not target.exists():
        try:
            content = get(url).content
        except RuntimeError as exc:
            return str(exc)
        target.write_bytes(content)
    return None


def main() -> None:
    (OUT / "listing").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(WORKERS) as pool:
        failures = [error for error in pool.map(download, sample_urls()) if error]
        print("sample downloaded;", len(failures), "failed", *failures, sep="\n", flush=True)
        weeks = pd.date_range("2023-01-01", "2026-12-23", freq="7D")
        rows = [row for listed in pool.map(list_week, weeks) for row in listed]
    listing = pd.DataFrame(rows).drop_duplicates()
    listing.to_csv(OUT / "listing.csv", index=False)
    print(len(listing), "forecast files listed")


if __name__ == "__main__":
    main()
