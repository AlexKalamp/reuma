"""Check the holidays package against dates confirmed elsewhere (see docs/data-notes.md)."""

from datetime import date

import holidays
import pytest


@pytest.mark.parametrize(
    ("year", "good_friday", "easter_monday"),
    [
        (2024, date(2024, 5, 3), date(2024, 5, 6)),
        (2025, date(2025, 4, 18), date(2025, 4, 21)),
        (2026, date(2026, 4, 10), date(2026, 4, 13)),
        (2027, date(2027, 4, 30), date(2027, 5, 3)),
    ],
)
def test_orthodox_easter(year, good_friday, easter_monday):
    greek = holidays.country_holidays("GR", years=year)
    assert good_friday in greek
    assert easter_monday in greek


def test_labour_day_2024_was_moved():
    greek = holidays.country_holidays("GR", years=2024)
    assert date(2024, 5, 1) not in greek
    assert date(2024, 5, 7) in greek
