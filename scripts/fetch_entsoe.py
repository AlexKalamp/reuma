"""Download Greek demand, its forecast, and the wind and solar forecast into data/raw/entsoe.

One XML file per dataset and quarter. Finished quarters are kept, so a rerun resumes.
"""

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from reuma.sources import SourceError
from reuma.sources.entsoe import DATASETS, fetch

FOLDER = Path("data/raw/entsoe")
WORKERS = 4


def download(job: tuple[str, pd.Timestamp, pd.Timestamp]) -> str:
    dataset, start, end = job
    path = FOLDER / f"{dataset}_{start:%Y%m%d}.xml"
    if path.exists():
        return ""
    try:
        text = fetch(dataset, start, end, token=os.environ.get("ENTSOE_API_TOKEN", ""))
    except SourceError as error:
        return str(error)
    path.write_text(text)
    return ""


def main() -> None:
    load_dotenv()
    FOLDER.mkdir(parents=True, exist_ok=True)
    today = pd.Timestamp.now(tz="UTC").normalize()
    # The current quarter is left out: it would be saved incomplete.
    edges = pd.date_range(pd.Timestamp("2023-01-01", tz="UTC"), today, freq="QS")
    quarters = list(zip(edges[:-1], edges[1:], strict=True))
    jobs = [(dataset, *quarter) for dataset in DATASETS for quarter in quarters]
    with ThreadPoolExecutor(WORKERS) as pool:
        problems = [problem for problem in pool.map(download, jobs) if problem]
    print(f"{len(jobs) - len(problems)} of {len(jobs)} files present")
    if problems:
        raise SystemExit("\n".join(problems))


if __name__ == "__main__":
    main()
