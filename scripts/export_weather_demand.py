"""Save one dot per day, temperature against demand, for the graph on the website's Method page.

Uses the stored training history. Stops at the end of 2025, because 2026 is the final test year
and its demand is not looked at before that test.
"""

import json
from datetime import date
from pathlib import Path

from reuma.days import ATHENS
from reuma.features import is_day_off
from reuma.history import read_demand, read_weather

LAST = date(2025, 12, 31)

if __name__ == "__main__":
    history = Path("data/history")
    demand, weather = read_demand(history), read_weather(history)
    days = []
    for day, hours in demand.groupby(demand.index.tz_convert(ATHENS).date):
        if day <= LAST and day in weather and hours.notna().all():
            temperature = float(weather[day]["temperature_2m"].mean())
            days.append(
                [str(day), round(temperature, 1), round(hours.mean()), int(is_day_off(day))]
            )
    path = Path("site/src/weather-demand.json")
    path.write_text(json.dumps({"days": days}, separators=(",", ":")) + "\n")
    print(f"{len(days)} days, {days[0][0]} to {days[-1][0]}")
