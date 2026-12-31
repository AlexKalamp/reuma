"""The daily jobs: forecast tomorrow, save the official forecasts, score finished days.

`clock` returns the current time. It is read again just before saving, because the status of a
forecast depends on when it was saved, not on when the job started. No job accepts a date, so
there is no way to ask for a forecast of a past day.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from reuma import records
from reuma.days import ATHENS, day_hours
from reuma.evaluate.backtest import NOT_INPUTS, training_days
from reuma.evaluate.metrics import same_as_last_week, score
from reuma.features import HISTORY_DAYS, InputGap, day_table
from reuma.history import add_demand, add_weather, read_demand, read_weather
from reuma.models import Blend, Ridge
from reuma.training import build_rows

VERSION = "v1"
LIVE_START = date(2027, 1, 1)  # 2026 is the final test year and gets no live record
FALLBACK_FROM = 9  # Athens hour; before this, a later run may still find this morning's demand
# Athens hour from which each official forecast may be saved: the legal publication deadline.
# Without this, a run delayed past midnight would save an early version, which is often revised.
OFFICIAL_FROM = {"official": 11, "wind_solar": 19}
SCORE_AFTER = 2  # days
SEED_ERRORS = "band_errors_backtest.csv"
BAND_DAYS, BAND_LOW, BAND_HIGH = 90, 0.1, 0.9

Clock = Callable[[], pd.Timestamp]


class NotReady(RuntimeError):
    """The data is not published or not final enough yet; a later run should try again."""


class NotLiveYet(ValueError):
    """The live record has not started."""


@dataclass(frozen=True)
class Folders:
    public: Path
    history: Path
    rehearsal: bool = False


def _stamp(time: pd.Timestamp, form: str = "%Y-%m-%dT%H:%MZ") -> str:
    return time.tz_convert("UTC").strftime(form)


def _now(clock: Clock) -> str:
    return _stamp(clock(), "%Y-%m-%dT%H:%M:%SZ")


def _numbers(values: pd.Series) -> list[float | None]:
    return [None if np.isnan(v) else round(float(v), 1) for v in values]


def _tomorrow(clock: Clock) -> date:
    return clock().tz_convert(ATHENS).date() + timedelta(days=1)


def _check_live(folders: Folders, target: date) -> None:
    if not folders.rehearsal and target < LIVE_START:
        raise NotLiveYet(f"the live record starts with {LIVE_START}")


def forecast(folders: Folders, sources, clock: Clock) -> str:
    """Forecast tomorrow, unless that has been done."""
    target = _tomorrow(clock)
    _check_live(folders, target)
    if records.path_for(folders.public, "forecasts", target).exists():
        return f"{target}: forecast already saved"

    demand = _update_history(folders.history, sources, target)
    weather = read_weather(folders.history)
    model_name, version = "blend", VERSION
    try:
        inputs = day_table(target, demand, weather)
    except InputGap as problem:
        if clock().tz_convert(ATHENS).hour < FALLBACK_FROM:
            raise NotReady(str(problem)) from None
        inputs = day_table(target, demand, weather, morning=False)
        model_name, version = "fallback", f"{VERSION}-fallback"

    values = _predict(folders.history, target, inputs, weather, model_name)
    low, high, basis = _band(folders, target, model_name)
    hour = inputs.index.tz_convert(ATHENS).hour
    until = inputs.attrs["newest_demand_end"]
    recent = demand[day_hours(target - timedelta(days=HISTORY_DAYS))[0] :]
    recent = recent[recent.index < until]
    record = {
        "target": str(target),
        "created": "",
        "status": "",
        "rehearsal": folders.rehearsal,
        "model": model_name,
        "version": f"{version}/{target:%Y-%m}",
        "demand_until": _stamp(until),
        "weather_run": _stamp(pd.Timestamp(inputs.attrs["weather_run"])),
        "filled_hours": inputs.attrs["filled_hours"],
        "band_basis": basis,
        "time": [_stamp(t) for t in inputs.index],
        "mw": _numbers(values),
        "low": _numbers(values + low.reindex(hour).to_numpy()),
        "high": _numbers(values + high.reindex(hour).to_numpy()),
        "inputs": {
            "demand_from": _stamp(recent.index[0]),
            "demand": _numbers(recent),
            "weather": {name: _numbers(column) for name, column in weather[target].items()},
        },
    }
    saved_at = clock()
    record["status"] = records.status(saved_at, target)
    record["created"] = _now(lambda: saved_at)
    records.write_once(folders.public, "forecasts", target, record)
    return f"{target}: saved {record['version']} forecast, {record['status']}"


def _update_history(folder: Path, sources, target: date) -> pd.Series:
    """Add finished days and any missing weather. Returns recent demand as published now."""
    today = target - timedelta(days=1)
    stored = read_demand(folder)
    next_day = stored.index[-1].tz_convert(ATHENS).date() + timedelta(days=1)
    first = min(next_day, target - timedelta(days=HISTORY_DAYS + 1))
    demand = sources.demand(first, today)
    add_demand(folder, demand, last_day=today - timedelta(days=1), today=today)

    known = read_weather(folder)
    needed = pd.date_range(max(known) + timedelta(days=1), target)
    add_weather(folder, {day.date(): sources.weather(day.date()) for day in needed})
    return demand


def _predict(
    folder: Path, target: date, inputs: pd.DataFrame, weather: dict, model_name: str
) -> pd.Series:
    """Fit on everything up to the end of last month, so the model changes once a month."""
    first = min(weather) + timedelta(days=7)
    last = training_days(target.replace(day=1))
    morning = model_name == "blend"
    rows, _ = build_rows(read_demand(folder), weather, first, last, morning=morning)
    rows = rows.dropna(subset="actual")
    model = Blend() if morning else Ridge()
    return model.fit(rows.drop(columns=NOT_INPUTS), rows["actual"]).predict(inputs)


def _band(folders: Folders, target: date, model_name: str) -> tuple[pd.Series, pd.Series, dict]:
    """Error range by clock hour over the last 90 days: live days first, then the backtest's."""
    seed = pd.read_csv(folders.history / SEED_ERRORS)
    seed["source"] = "backtest_days"
    live = []
    for day, record in records.read_all(folders.public, "scores").items():
        if record["model"] == model_name and day <= training_days(target):
            hours = pd.DatetimeIndex(record["time"]).tz_convert(ATHENS).hour
            errors = np.subtract(record["actual"], record["ours"])
            live.append(
                pd.DataFrame(
                    {"date": str(day), "hour": hours, "error": errors, "source": "live_days"}
                )
            )
    errors = pd.concat([seed[seed["model"] == model_name], *live])
    days = sorted(errors["date"].unique())[-BAND_DAYS:]
    if len(days) < BAND_DAYS:
        raise ValueError(f"only {len(days)} days of past errors for the {model_name} band")
    errors = errors[errors["date"].isin(days)]
    by_hour = errors.groupby("hour")["error"]
    counted = errors.groupby("source")["date"].nunique()
    basis = {name: int(counted.get(name, 0)) for name in ("backtest_days", "live_days")}
    return by_hour.quantile(BAND_LOW), by_hour.quantile(BAND_HIGH), basis


def snapshot(folders: Folders, sources, clock: Clock) -> str:
    """Save the official load forecast for tomorrow as it stands now."""
    return _save_official(
        folders, clock, "official", lambda day: sources.load_forecast(day).to_frame("mw")
    )


def wind_solar(folders: Folders, sources, clock: Clock) -> str:
    """Save the official wind and solar forecast for tomorrow as it stands now."""
    return _save_official(folders, clock, "wind_solar", sources.wind_solar)


def _save_official(folders: Folders, clock: Clock, kind: str, fetch: Callable) -> str:
    target = _tomorrow(clock)
    _check_live(folders, target)
    if records.path_for(folders.public, kind, target).exists():
        return f"{target}: {kind} already saved"
    if clock().tz_convert(ATHENS).hour < OFFICIAL_FROM[kind]:
        raise NotReady(f"{target}: {kind} is saved from {OFFICIAL_FROM[kind]}:00 Athens")
    table = fetch(target).reindex(day_hours(target))
    if table.isna().any(axis=None):
        raise InputGap(f"{target}: the {kind} forecast is incomplete")
    saved_at = clock()
    records.status(saved_at, target)  # refuses a day that has started
    record = {
        "target": str(target),
        "fetched": _now(lambda: saved_at),
        "rehearsal": folders.rehearsal,
        "time": [_stamp(t) for t in table.index],
        **{name: _numbers(column) for name, column in table.items()},
    }
    records.write_once(folders.public, kind, target, record)
    return f"{target}: saved {kind}"


def saved_early(kind: str, record: dict) -> bool:
    """Was this official copy saved before its deadline? Then comparing with it is not fair."""
    day_before = pd.Timestamp(record["target"]) - pd.Timedelta(days=1)
    due = (day_before + pd.Timedelta(hours=OFFICIAL_FROM[kind])).tz_localize(ATHENS)
    return bool(pd.Timestamp(record["fetched"]) < due)


def score_days(folders: Folders, sources, clock: Clock) -> str:
    """Score every finished day that has a forecast and no score yet."""
    if folders.rehearsal:
        raise ValueError("rehearsals are never scored")
    today = clock().tz_convert(ATHENS).date()
    scored = records.read_all(folders.public, "scores")
    messages = []
    for target, saved in records.read_all(folders.public, "forecasts").items():
        if target in scored or target > today - timedelta(days=SCORE_AFTER):
            continue
        demand = sources.demand(target - timedelta(days=7), target)
        hours = day_hours(target)
        if demand.reindex(hours).isna().any():
            messages.append(f"{target}: not scored, actual demand is incomplete")
            continue
        records.write_once(
            folders.public, "scores", target, _score_record(folders, saved, demand, hours, clock)
        )
        messages.append(f"{target}: scored")
    write_summary(folders.public, today)
    return "\n".join(messages) or "nothing to score"


def _score_record(
    folders: Folders, saved: dict, demand: pd.Series, hours: pd.DatetimeIndex, clock: Clock
) -> dict:
    target = date.fromisoformat(saved["target"])
    official = records.read_all(folders.public, "official").get(target)
    table = pd.DataFrame(
        {
            "actual": demand.reindex(hours),
            "ours": saved["mw"],
            "official": official["mw"] if official else np.nan,
            "last_week": same_as_last_week(demand).reindex(hours),
        },
        index=hours,
        dtype=float,
    )
    early = bool(official) and saved_early("official", official)
    names = ["ours", "last_week"] + (["official"] if official and not early else [])
    common = table.dropna(subset=["actual", *names])  # every forecast on the same hours
    if common.empty:
        raise InputGap(f"{target}: demand a week earlier is missing")
    results = {name: _rounded(score(common["actual"], common[name])) for name in names}
    return {
        "target": saved["target"],
        "scored": _now(clock),
        "status": saved["status"],
        "model": saved["model"],
        "version": saved["version"],
        "official_early": early,
        "scores": {"ours": results["ours"], "official": results.get("official")}
        | {"last_week": results["last_week"]},
        "time": [_stamp(t) for t in hours],
        **{name: _numbers(column) for name, column in table.items()},
    }


def _rounded(result: dict[str, float]) -> dict[str, float]:
    return {name: round(float(value), 2) for name, value in result.items()} | {
        "hours": int(result["hours"])
    }


def write_summary(root: Path, today: date) -> None:
    """Totals for the site. Rebuilt from the records every time, so this file may change."""
    forecasts, scores = records.read_all(root, "forecasts"), records.read_all(root, "scores")
    if not forecasts:
        return
    # A day that has started without a forecast is missed for good.
    begun = [day.date() for day in pd.date_range(min(forecasts), today)]
    on_time = {day: r for day, r in scores.items() if r["status"] == "on time"}
    fair = {day: r for day, r in on_time.items() if r["scores"]["official"]}
    recent = {day: r for day, r in fair.items() if day > today - timedelta(days=30)}
    summary = {
        "updated": str(today),
        "first_day": str(min(forecasts)),
        "forecasts": len(forecasts),
        "missed": [str(day) for day in begun if day not in forecasts],
        "late": sum(r["status"] == "late" for r in forecasts.values()),
        "fallback": sum(r["model"] == "fallback" for r in forecasts.values()),
        "without_official": len(on_time) - len(fair),
        "last_30_days": totals(recent),
        "all": totals(fair),
    }
    (root / "summary.json").write_text(json.dumps(summary, indent=1) + "\n")


def totals(scores: dict[date, dict]) -> dict:
    """Averages over hours, on days that are on time and have all three forecasts."""
    result: dict = {"days": len(scores)}
    if not scores:
        return result
    for name in ("ours", "official", "last_week"):
        parts = [record["scores"][name] for record in scores.values()]
        hours = sum(part["hours"] for part in parts)
        result[name] = {
            measure: round(sum(part[measure] * part["hours"] for part in parts) / hours, 2)
            for measure in ("MAE", "MAPE", "bias")
        }
    return result
