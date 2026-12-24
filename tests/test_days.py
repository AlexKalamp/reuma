from datetime import date

import pandas as pd
import pytest

from reuma.days import ATHENS, BRUSSELS, day_hours


@pytest.mark.parametrize(
    ("day", "hours"),
    [
        (date(2025, 3, 29), 24),
        (date(2025, 3, 30), 23),  # clocks go forward
        (date(2025, 10, 26), 25),  # clocks go back
    ],
)
def test_number_of_hours(day, hours):
    index = day_hours(day, ATHENS)
    assert len(index) == hours
    assert index.is_unique
    assert str(index.tz) == "UTC"


def test_athens_day_starts_at_local_midnight_in_utc():
    assert day_hours(date(2025, 1, 10), ATHENS)[0] == pd.Timestamp("2025-01-09 22:00", tz="UTC")
    assert day_hours(date(2025, 7, 10), ATHENS)[0] == pd.Timestamp("2025-07-09 21:00", tz="UTC")


def test_brussels_day_starts_one_hour_after_athens_day():
    day = date(2025, 7, 10)
    gap = day_hours(day, BRUSSELS)[0] - day_hours(day, ATHENS)[0]
    assert gap == pd.Timedelta(hours=1)
