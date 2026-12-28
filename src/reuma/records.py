"""Public records: one JSON file per day and kind, written once and never changed."""

import json
import os
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

from reuma.days import ATHENS

DEADLINE_HOUR = 11


class AlreadySaved(FileExistsError):
    """A record for this day exists, and records are never replaced."""


class TooLate(ValueError):
    """The target day has started, so a forecast for it would not be a forecast."""


def status(created: pd.Timestamp, target: date) -> str:
    """ "on time" up to 11:00 Athens the day before; "late" until the target day starts."""
    day_before = pd.Timestamp(target - timedelta(days=1))
    deadline = (day_before + pd.Timedelta(hours=DEADLINE_HOUR)).tz_localize(ATHENS)
    if created >= pd.Timestamp(target).tz_localize(ATHENS):
        raise TooLate(f"{target} has already started")
    return "on time" if created <= deadline else "late"


def path_for(root: Path, kind: str, target: date) -> Path:
    return root / kind / f"{target}.json"


def write_once(root: Path, kind: str, target: date, record: dict) -> Path:
    """Save a record. The file appears complete or not at all, and an existing one is kept."""
    lines = [f"{json.dumps(k)}: {json.dumps(v, allow_nan=False)}" for k, v in record.items()]
    text = "{\n" + ",\n".join(lines) + "\n}\n"
    path = path_for(root, kind, target)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(f".{os.getpid()}.part")
    try:
        partial.write_text(text)
        os.link(partial, path)  # unlike a rename, this fails if the record exists
    except FileExistsError:
        raise AlreadySaved(f"{path} exists") from None
    finally:
        partial.unlink(missing_ok=True)
    return path


def read_all(root: Path, kind: str) -> dict[date, dict]:
    files = sorted((root / kind).glob("*.json"))
    return {date.fromisoformat(path.stem): json.loads(path.read_text()) for path in files}
