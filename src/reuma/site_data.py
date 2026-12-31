"""Turn the saved records into the small files that the website reads.

Every number on the site comes from here or straight from a record; the browser only displays.
Rehearsals live in another folder, and a rehearsal found among the real records is refused.
"""

import json
import shutil
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import holidays
import numpy as np
import pandas as pd

from reuma import records
from reuma.days import ATHENS, day_hours
from reuma.evaluate.significance import diebold_mariano
from reuma.features import COOLING_ABOVE, HEATING_BELOW, is_holiday
from reuma.history import read_weather
from reuma.jobs import saved_early, totals

ENOUGH_DAYS = 30
SIGNIFICANT = 0.05
WINDOW = 3  # hours
WEEK = timedelta(days=7)
NOTICEABLE = 0.5  # degrees of heating or cooling need, averaged over the day


def build(root: Path, out: Path, now: pd.Timestamp, history: Path) -> None:
    """Write index.json and one file per forecast day."""
    weather = read_weather(history)
    today = now.tz_convert(ATHENS).date()
    saved = {
        kind: records.read_all(root, kind)
        for kind in ("forecasts", "official", "wind_solar", "scores")
    }
    if any(record.get("rehearsal") for record in saved["forecasts"].values()):
        raise ValueError("a rehearsal is among the real forecasts")
    shutil.rmtree(out, ignore_errors=True)
    (out / "days").mkdir(parents=True)
    for day, forecast in saved["forecasts"].items():
        page = _day(
            forecast, *(saved[kind].get(day) for kind in ("official", "wind_solar", "scores"))
        )
        page["week_earlier"] = against_week_earlier(forecast, weather)
        _write(out / "days" / f"{day}.json", page)
    _write(out / "index.json", _index(saved["forecasts"], saved["scores"], today))


def _write(path: Path, content: dict) -> None:
    path.write_text(json.dumps(content, allow_nan=False, separators=(",", ":")))


def _index(forecasts: dict, scores: dict, today: date) -> dict:
    if not forecasts:
        return {"updated": str(today), "first": None, "latest": None, "days": {}}
    days = {day: "scored" if day in scores else "forecast" for day in forecasts}
    begun = (day.date() for day in pd.date_range(min(forecasts), today))
    days |= {day: "missed" for day in begun if day not in forecasts}
    states = list(days.values())
    fair = {
        day: record
        for day, record in scores.items()
        if record["status"] == "on time" and record["scores"]["official"]
    }
    recent = {day: record for day, record in fair.items() if day > today - timedelta(days=30)}
    difference = pd.Series(
        {
            day: r["scores"]["ours"]["MAE"] - r["scores"]["official"]["MAE"]
            for day, r in fair.items()
        },
        dtype=float,
    )
    return {
        "updated": str(today),
        "first": str(min(forecasts)),
        "latest": str(max(forecasts)),
        "days": {str(day): days[day] for day in sorted(days)},
        "counts": {
            "scored": states.count("scored"),
            "missed": states.count("missed"),
            "late": sum(r["status"] == "late" for r in forecasts.values()),
            "fallback": sum(r["model"] == "fallback" for r in forecasts.values()),
            "no_official": sum(
                r["status"] == "on time" and not r["scores"]["official"] for r in scores.values()
            ),
        },
        "scoreboard": {
            "last_30_days": totals(recent),
            "all": totals(fair),
            "verdict": verdict(difference),
        },
    }


def verdict(difference: pd.Series) -> str:
    """Who is better, from daily errors (ours minus official)? Only with days and evidence."""
    if len(difference) < ENOUGH_DAYS:
        return "too early"
    test = diebold_mariano(difference)
    if test["p"] >= SIGNIFICANT:
        return "close"
    return "ours" if test["mean"] < 0 else "official"


def _day(forecast: dict, official: dict | None, wind_solar: dict | None, score: dict | None):
    share = green = None
    if wind_solar:
        sources = [
            wind_solar[k] for k in ("solar", "wind_onshore", "wind_offshore") if k in wind_solar
        ]
        made, demand = np.sum(sources, axis=0), np.array(forecast["mw"])
        share = [round(float(v), 1) for v in made / demand * 100]
        first, end = greenest_window(share)
        green = {
            "first": first,
            "end": end,
            "share": round(float(np.mean(share[first:end]))),
            "day_share": round(float(made.sum() / demand.sum() * 100)),
        }
    keep = ("target", "created", "status", "model", "version", "time", "mw", "low", "high")
    return {key: forecast[key] for key in keep} | {
        "against_week": peak_against_week(forecast),
        "official": official["mw"] if official else None,
        "official_early": bool(official) and saved_early("official", official),
        "share": share,
        "green": green,
        "actual": score["actual"] if score else None,
        "last_week": score["last_week"] if score else None,
        "scores": score["scores"] if score else None,
    }


def greenest_window(share: list[float]) -> tuple[int, int]:
    """First hour and end (exclusive) of the run of 3 or more hours with the highest average."""
    n = len(share)
    runs = [(a, b) for a in range(n) for b in range(a + WINDOW, n + 1)]
    return max(
        runs, key=lambda run: (round(float(np.mean(share[run[0] : run[1]])), 6), -run[0], -run[1])
    )


def _recent_demand(forecast: dict) -> pd.Series:
    """The demand the forecast was made from, as it was saved with it."""
    values = forecast["inputs"]["demand"]
    index = pd.date_range(forecast["inputs"]["demand_from"], periods=len(values), freq="h")
    return pd.Series(values, index=index, dtype=float)


@lru_cache
def _holiday_names(year: int, language: str) -> dict[date, str]:
    return dict(holidays.country_holidays("GR", years=year, language=language))


def _holiday(day: date) -> dict[str, str] | None:
    if not is_holiday(day):
        return None
    return {"en": _holiday_names(day.year, "en_US")[day], "el": _holiday_names(day.year, "el")[day]}


def _need(temperature: pd.Series) -> float:
    """Degrees of heating or cooling needed, averaged over the day."""
    heating = (HEATING_BELOW - temperature).clip(lower=0)
    return float((heating + (temperature - COOLING_ABOVE).clip(lower=0)).mean())


def against_week_earlier(forecast: dict, weather: dict[date, pd.DataFrame]) -> dict | None:
    """What differs from the same weekday a week earlier. Both temperatures are forecasts."""
    target = date.fromisoformat(forecast["target"])
    earlier = target - WEEK
    saved = forecast["inputs"]["weather"].get("temperature_2m")
    demand = _recent_demand(forecast).reindex(day_hours(earlier)).mean(skipna=False)
    if not saved or earlier not in weather or np.isnan(demand):
        return None
    now, then = pd.Series(saved, dtype=float), weather[earlier]["temperature_2m"]
    change = _need(now) - _need(then)
    effect = "little" if abs(change) < NOTICEABLE else "up" if change > 0 else "down"
    expected = float(np.mean(forecast["mw"]))

    def side(day: date, temperature: pd.Series, mw: float) -> dict:
        values = {
            name: round(float(getattr(temperature, name)()), 1) for name in ("mean", "min", "max")
        }
        return {"date": str(day), "temperature": values, "holiday": _holiday(day), "mw": round(mw)}

    return {
        "target": side(target, now, expected),
        "earlier": side(earlier, then, float(demand)),
        "weather_effect": effect,
        "change": round((expected / float(demand) - 1) * 100),
    }


def peak_against_week(forecast: dict) -> int | None:
    """Forecast peak against the average daily peak of the last 7 full days, in percent."""
    target = date.fromisoformat(forecast["target"])
    demand = _recent_demand(forecast)
    peaks = [demand.reindex(day_hours(target - timedelta(days=back))).max() for back in range(2, 9)]
    if np.isnan(peaks).any():
        return None
    return round((max(forecast["mw"]) / float(np.mean(peaks)) - 1) * 100)
