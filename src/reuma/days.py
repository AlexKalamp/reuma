"""Calendar days as lists of UTC hours, so clock-change days get 23 or 25 hours."""

from datetime import date, timedelta

import pandas as pd

ATHENS = "Europe/Athens"
BRUSSELS = "Europe/Brussels"


def day_hours(day: date, tz: str = ATHENS) -> pd.DatetimeIndex:
    """Start of every hour in one calendar day of `tz`, in UTC."""
    start = pd.Timestamp(day).tz_localize(tz).tz_convert("UTC")
    end = pd.Timestamp(day + timedelta(days=1)).tz_localize(tz).tz_convert("UTC")
    return pd.date_range(start, end, freq="h", inclusive="left")
