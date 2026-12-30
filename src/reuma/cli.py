"""python -m reuma.cli <forecast|snapshot|wind-solar|score|site> [--rehearsal]"""

import argparse
import os
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from reuma import jobs, site_data
from reuma.sources.live import LiveSources

COMMANDS = {
    "forecast": jobs.forecast,
    "snapshot": jobs.snapshot,
    "wind-solar": jobs.wind_solar,
    "score": jobs.score_days,
}


def main() -> None:
    parser = argparse.ArgumentParser(prog="reuma")
    parser.add_argument("command", choices=[*COMMANDS, "site"])
    parser.add_argument(
        "--rehearsal", action="store_true", help="write to data/rehearsal, which is never scored"
    )
    options = parser.parse_args()
    if options.command == "site":  # always from the public record
        now = pd.Timestamp.now(tz="UTC")
        site_data.build(Path("data/public"), Path("site/public/data"), now, Path("data/history"))
        return
    load_dotenv(".env")
    folders = jobs.Folders(
        Path("data/rehearsal" if options.rehearsal else "data/public"),
        Path("data/history"),
        rehearsal=options.rehearsal,
    )
    sources = LiveSources(os.environ.get("ENTSOE_API_TOKEN", ""))
    try:
        print(COMMANDS[options.command](folders, sources, lambda: pd.Timestamp.now(tz="UTC")))
    except jobs.NotReady as reason:
        print(f"Not ready, a later run will try again: {reason}")
    except jobs.NotLiveYet as reason:
        print(f"Nothing saved: {reason}")


if __name__ == "__main__":
    main()
