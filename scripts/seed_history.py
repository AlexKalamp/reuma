"""Build data/history once: demand and weather for training, and starting errors for the band.

Demand and weather run up to yesterday. The starting errors are the 2025 backtest's for October
to December, because 2026 is the final test year and its errors must not be calculated yet.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from reuma.days import ATHENS
from reuma.evaluate.backtest import rolling
from reuma.history import add_demand, add_weather, read_demand, read_weather
from reuma.jobs import SEED_ERRORS
from reuma.models import Blend, Ridge
from reuma.sources.live import LiveSources
from reuma.training import build_rows
from reuma.weather import FIRST_TARGET, cache_run, for_target, run_for

HISTORY, RUNS = Path("data/history"), Path("data/cache/weather")
FIRST_DEMAND = date(2024, 3, 1)


def seed_demand(sources: LiveSources, today: date) -> None:
    edges = [d.date() for d in pd.date_range(FIRST_DEMAND, today, freq="3MS")] + [today]
    parts = [(a, b - timedelta(days=1)) for a, b in zip(edges[:-1], edges[1:], strict=True)]
    with ThreadPoolExecutor(3) as pool:
        demand = pd.concat(pool.map(lambda part: sources.demand(*part), parts))
    add_demand(HISTORY, demand, last_day=today - timedelta(days=1), today=today)


def seed_weather(today: date) -> None:
    days = [d.date() for d in pd.date_range(FIRST_TARGET, today)]
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda day: cache_run(run_for(day), RUNS), days))
    add_weather(HISTORY, {day: for_target(day, RUNS) for day in days})


def seed_errors() -> None:
    demand, weather = read_demand(HISTORY), read_weather(HISTORY)
    first, last = FIRST_TARGET + timedelta(days=7), date(2025, 12, 31)
    tables = []
    for name, model, morning in (("blend", Blend, True), ("fallback", Ridge, False)):
        rows, _ = build_rows(demand, weather, first, last, morning=morning)
        error = (rows["actual"] - rolling(rows, model, 2025, first_month=10)).dropna()
        local = error.index.tz_convert(ATHENS)
        tables.append(
            pd.DataFrame(
                {"model": name, "date": local.date, "hour": local.hour, "error": error.round(1)}
            )
        )
    pd.concat(tables).to_csv(HISTORY / SEED_ERRORS, index=False)


if __name__ == "__main__":
    load_dotenv(".env")
    now = pd.Timestamp.now(tz=ATHENS).date()
    seed_weather(now)
    seed_demand(LiveSources(os.environ.get("ENTSOE_API_TOKEN", "")), now)
    seed_errors()
    print("demand hours", len(read_demand(HISTORY)), "weather days", len(read_weather(HISTORY)))
