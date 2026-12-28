"""Store the weather run behind each target day, March 2024 to December 2025. Can be resumed.

Each run counts as five requests. The limits are 600 a minute and 5,000 an hour.
"""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import pandas as pd

from reuma.sources import SourceError
from reuma.weather import FIRST_TARGET, cache_run, run_for

FOLDER = Path("data/cache/weather")
LAST_TARGET = date(2025, 12, 31)
SECONDS_PER_RUN = 1.1  # for each of two workers: about 110 runs a minute


def store(target: pd.Timestamp) -> str:
    started = time.monotonic()
    run = run_for(target.date())
    if (FOLDER / f"{run:%Y%m%dT%H}.csv").exists():
        return ""
    try:
        cache_run(run, FOLDER)
    except SourceError as error:
        return str(error)
    time.sleep(max(0.0, SECONDS_PER_RUN - (time.monotonic() - started)))
    return ""


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    targets = pd.date_range(FIRST_TARGET, LAST_TARGET)
    with ThreadPoolExecutor(2) as pool:
        problems = [problem for problem in pool.map(store, targets) if problem]
    print(f"{len(targets) - len(problems)} of {len(targets)} runs stored")
    if problems:
        raise SystemExit("\n".join(problems[:10]))
