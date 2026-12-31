import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from reuma.days import ATHENS, day_hours
from reuma.records import write_once
from reuma.site_data import (
    against_week_earlier,
    build,
    greenest_window,
    peak_against_week,
    verdict,
)

NOW = pd.Timestamp("2027-02-10 20:00", tz=ATHENS)


def stamps(day):
    return [t.strftime("%Y-%m-%dT%H:%MZ") for t in day_hours(day)]


def save_day(
    root, day, *, status="on time", ours=10.0, official=20.0, scored=True, noise=0.0, fetched=20
):
    hours = stamps(day)
    fetched = pd.Timestamp(day - timedelta(days=1)).tz_localize(ATHENS) + pd.Timedelta(
        hours=fetched
    )
    fetched = fetched.tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
    n = len(hours)
    first = day_hours(day - timedelta(days=9))[0]
    known = pd.date_range(first, day_hours(day - timedelta(days=1))[6], freq="h")
    write_once(
        root,
        "forecasts",
        day,
        {
            "target": str(day),
            "created": "2027-01-01T06:00:00Z",
            "status": status,
            "rehearsal": False,
            "model": "blend",
            "version": "v1/2027-01",
            "demand_until": "x",
            "weather_run": "x",
            "filled_hours": 0,
            "band_basis": {},
            "time": hours,
            "mw": [5000.0] * n,
            "low": [4900.0] * n,
            "high": [5100.0] * n,
            "inputs": {
                "demand_from": first.strftime("%Y-%m-%dT%H:%MZ"),
                "demand": [4000.0] * len(known),
                "weather": {},
            },
        },
    )
    write_once(
        root,
        "official",
        day,
        {"target": str(day), "fetched": fetched, "time": hours, "mw": [5020.0] * n},
    )
    write_once(
        root,
        "wind_solar",
        day,
        {
            "target": str(day),
            "fetched": fetched,
            "rehearsal": False,
            "time": hours,
            "solar": [1000.0] * n,
            "wind_onshore": [500.0] * n,
        },
    )
    if scored:
        scores = {
            name: {"MAE": mae + noise, "RMSE": mae, "MAPE": mae / 50, "bias": 0.0, "hours": n}
            for name, mae in (("ours", ours), ("official", official), ("last_week", 90.0))
        }
        write_once(
            root,
            "scores",
            day,
            {
                "target": str(day),
                "status": status,
                "model": "blend",
                "scores": scores,
                "time": hours,
                "actual": [5010.0] * n,
                "last_week": [4910.0] * n,
            },
        )


def test_empty_record_gives_an_empty_site(tmp_path):
    build(tmp_path / "public", tmp_path / "out", NOW, tmp_path / "history")
    index = json.loads((tmp_path / "out" / "index.json").read_text())
    assert index["latest"] is None
    assert index["days"] == {}
    assert index["updated"] == "2027-02-10"


def test_index_and_day_files(tmp_path):
    root, out = tmp_path / "public", tmp_path / "out"
    save_day(root, date(2027, 2, 8))
    save_day(root, date(2027, 2, 11), status="late", scored=False)
    build(root, out, NOW, tmp_path / "history")
    index = json.loads((out / "index.json").read_text())
    assert index["latest"] == "2027-02-11"
    assert index["first"] == "2027-02-08"
    assert index["days"]["2027-02-08"] == "scored"
    assert index["days"]["2027-02-09"] == "missed"
    assert index["days"]["2027-02-10"] == "missed"
    assert index["days"]["2027-02-11"] == "forecast"
    assert index["counts"] == {
        "scored": 1,
        "missed": 2,
        "late": 1,
        "fallback": 0,
        "no_official": 0,
    }
    day = json.loads((out / "days" / "2027-02-08.json").read_text())
    assert day["actual"] == [5010.0] * 24
    assert day["share"] == [30.0] * 24
    assert day["against_week"] == 25
    assert "inputs" not in day
    later = json.loads((out / "days" / "2027-02-11.json").read_text())
    assert later["actual"] is None and later["scores"] is None


def test_missing_official_and_wind_are_left_empty(tmp_path):
    root = tmp_path / "public"
    save_day(root, date(2027, 2, 11), scored=False)
    (root / "official" / "2027-02-11.json").unlink()
    (root / "wind_solar" / "2027-02-11.json").unlink()
    build(root, tmp_path / "out", NOW, tmp_path / "history")
    day = json.loads((tmp_path / "out" / "days" / "2027-02-11.json").read_text())
    assert day["official"] is None and day["share"] is None and day["green"] is None


def test_an_early_official_copy_is_marked(tmp_path):
    root, out = tmp_path / "public", tmp_path / "out"
    save_day(root, date(2027, 2, 7), fetched=1)
    path = root / "scores" / "2027-02-07.json"
    record = json.loads(path.read_text())
    record["scores"]["official"] = None  # as score_days saves it
    path.write_text(json.dumps(record))
    save_day(root, date(2027, 2, 8))
    build(root, out, NOW, tmp_path / "history")
    early = json.loads((out / "days" / "2027-02-07.json").read_text())
    assert early["official_early"] is True and early["official"] == [5020.0] * 24
    assert json.loads((out / "days" / "2027-02-08.json").read_text())["official_early"] is False
    index = json.loads((out / "index.json").read_text())
    assert index["scoreboard"]["all"]["days"] == 1
    assert index["counts"]["no_official"] == 1


def test_a_rehearsal_record_is_refused(tmp_path):
    write_once(tmp_path, "forecasts", date(2027, 2, 8), {"rehearsal": True, "status": "late"})
    with pytest.raises(ValueError, match="rehearsal"):
        build(tmp_path, tmp_path / "out", NOW, tmp_path / "history")


def test_scoreboard_matches_the_saved_scores(tmp_path):
    root = tmp_path / "public"
    for back in range(40):
        save_day(root, date(2027, 2, 8) - timedelta(days=back), ours=10.0 + back)
    save_day(root, date(2027, 2, 9), status="late", ours=9999.0)
    build(root, tmp_path / "out", NOW, tmp_path / "history")
    board = json.loads((tmp_path / "out" / "index.json").read_text())["scoreboard"]
    assert board["all"]["days"] == 40
    assert board["all"]["ours"]["MAE"] == pytest.approx(10 + 39 / 2)
    assert board["last_30_days"]["days"] == 28  # calendar days, 12 January to 10 February
    assert board["last_30_days"]["ours"]["MAE"] == pytest.approx(10 + 27 / 2)


def test_verdict_waits_for_thirty_days_and_then_needs_evidence():
    rng = np.random.default_rng(0)
    clear = pd.Series(rng.normal(-20, 5, 60))
    assert verdict(clear.iloc[:29]) == "too early"
    assert verdict(clear) == "ours"
    assert verdict(-clear) == "official"
    noise = pd.Series(rng.normal(0, 40, 60))
    assert verdict(noise - noise.mean()) == "close"


def test_greenest_window_is_the_best_run_of_at_least_three_hours():
    share = [0, 10, 90, 80, 85, 20, 0]
    assert greenest_window(share) == (2, 5)
    assert greenest_window([50] * 24) == (0, 3)  # a tie goes to the earliest and shortest
    assert greenest_window([0] * 22 + [60, 60, 60]) == (22, 25)  # a 25-hour day


def test_peak_against_the_average_peak_of_the_last_seven_full_days():
    target = date(2027, 2, 11)
    index = pd.date_range(day_hours(date(2027, 2, 2))[0], day_hours(date(2027, 2, 10))[5], freq="h")
    demand = pd.Series(1000.0, index=index)
    for back in range(2, 9):
        demand[day_hours(target - timedelta(days=back))[19]] = 2000.0
    demand[day_hours(date(2027, 2, 2))[3]] = 9000.0  # nine days before: outside the week
    record = {
        "target": str(target),
        "mw": [1500.0, 2100.0],
        "inputs": {"demand_from": index[0].strftime("%Y-%m-%dT%H:%MZ"), "demand": demand.tolist()},
    }
    assert peak_against_week(record) == 5


def week_record(target, temperature, mw=6000.0, earlier_mw=5000.0):
    index = pd.date_range(
        day_hours(target - timedelta(days=9))[0], day_hours(target - timedelta(days=1))[5], freq="h"
    )
    demand = pd.Series(1.0, index=index)
    demand[day_hours(target - timedelta(days=7))] = earlier_mw
    return {
        "target": str(target),
        "mw": [mw] * 24,
        "inputs": {
            "demand_from": index[0].strftime("%Y-%m-%dT%H:%MZ"),
            "demand": demand.tolist(),
            "weather": {"temperature_2m": [temperature] * 24},
        },
    }


def weather_of(day, temperature):
    return {day: pd.DataFrame({"temperature_2m": temperature}, index=day_hours(day))}


def test_comparison_with_the_same_weekday_a_week_earlier():
    target, earlier = date(2027, 1, 6), date(2026, 12, 30)
    result = against_week_earlier(week_record(target, 5.0), weather_of(earlier, 9.0))
    assert result["target"]["holiday"] == {"en": "Epiphany", "el": "Θεοφάνεια"}
    assert result["earlier"]["holiday"] is None
    assert result["earlier"]["date"] == "2026-12-30"
    assert result["target"]["temperature"] == {"mean": 5.0, "min": 5.0, "max": 5.0}
    assert (result["target"]["mw"], result["earlier"]["mw"], result["change"]) == (6000, 5000, 20)
    assert result["weather_effect"] == "up"


@pytest.mark.parametrize(
    ("now", "then", "effect"),
    [(9.0, 5.0, "down"), (35.0, 30.0, "up"), (28.0, 33.0, "down"), (18.0, 19.0, "little")],
)
def test_weather_effect_follows_heating_and_cooling_need(now, then, effect):
    target = date(2027, 2, 10)
    record = week_record(target, now)
    weather = weather_of(target - timedelta(days=7), then)
    assert against_week_earlier(record, weather)["weather_effect"] == effect


def test_no_comparison_when_something_is_missing():
    target = date(2027, 2, 10)
    earlier = target - timedelta(days=7)
    assert against_week_earlier(week_record(target, 9.0), {}) is None
    gap = week_record(target, 9.0, earlier_mw=np.nan)
    assert against_week_earlier(gap, weather_of(earlier, 9.0)) is None
