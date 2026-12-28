"""How far does ENTSO-E's Greek demand reach right now? Appends one line to a local log.

Run on several mornings between 07:00 and 11:00 Athens. The cutoff in SPEC.md is 06:00.
"""

import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from reuma.days import ATHENS
from reuma.sources.entsoe import fetch, parse

LOG = Path("data/cache/morning_hours.csv")

if __name__ == "__main__":
    load_dotenv()
    now = pd.Timestamp.now(tz="UTC").floor("s")
    today = now.tz_convert(ATHENS).normalize().tz_convert("UTC")
    xml = fetch(
        "load",
        today - pd.Timedelta(days=1),
        today + pd.Timedelta(days=1),
        token=os.environ.get("ENTSOE_API_TOKEN", ""),
    )
    raw = parse(xml)
    end = (raw["time"] + pd.to_timedelta(raw["minutes"], unit="min")).max()
    line = f"{now.tz_convert(ATHENS):%Y-%m-%d %H:%M},{end.tz_convert(ATHENS):%Y-%m-%d %H:%M}"
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if not LOG.exists():
        LOG.write_text("checked_athens,demand_known_until_athens\n")
    with LOG.open("a") as log:
        log.write(line + "\n")
    print(line)
