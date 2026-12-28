import json
from datetime import date

import pandas as pd
import pytest

from reuma.records import AlreadySaved, TooLate, read_all, status, write_once

TARGET = date(2027, 1, 15)


def athens(text):
    return pd.Timestamp(text, tz="Europe/Athens")


def test_a_saved_record_cannot_be_overwritten(tmp_path):
    path = write_once(tmp_path, "forecasts", TARGET, {"mw": [1]})
    assert path == tmp_path / "forecasts" / "2027-01-15.json"
    with pytest.raises(AlreadySaved):
        write_once(tmp_path, "forecasts", TARGET, {"mw": [2]})
    assert json.loads(path.read_text()) == {"mw": [1]}
    assert [p.name for p in path.parent.iterdir()] == ["2027-01-15.json"]


def test_a_failed_write_leaves_nothing_behind(tmp_path):
    with pytest.raises(ValueError):
        write_once(tmp_path, "forecasts", TARGET, {"mw": [float("nan")]})
    assert read_all(tmp_path, "forecasts") == {}
    assert not list(tmp_path.rglob("*.*"))


def test_status_changes_at_eleven_and_at_midnight():
    assert status(athens("2027-01-14 11:00:00"), TARGET) == "on time"
    assert status(athens("2027-01-14 11:00:01"), TARGET) == "late"
    assert status(athens("2027-01-14 23:59:59"), TARGET) == "late"
    with pytest.raises(TooLate):
        status(athens("2027-01-15 00:00:00"), TARGET)


def test_deadline_follows_summer_time():
    assert status(pd.Timestamp("2027-07-14T08:00Z"), date(2027, 7, 15)) == "on time"
    assert status(pd.Timestamp("2027-01-14T09:00Z"), TARGET) == "on time"
    assert status(pd.Timestamp("2027-07-14T08:00:01Z"), date(2027, 7, 15)) == "late"
