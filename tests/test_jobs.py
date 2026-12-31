import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from reuma import jobs
from reuma.days import ATHENS, day_hours
from reuma.features import InputGap
from reuma.history import add_demand, add_weather, read_demand
from reuma.records import read_all
from reuma.sources import SourceError

TARGET = date(2027, 6, 15)
MORNING = pd.Timestamp("2027-06-14 07:20", tz=ATHENS)
FIRST = date(2027, 3, 1)


def demand_between(first, last):
    index = pd.date_range(day_hours(first)[0], day_hours(last)[-1], freq="h")
    local = index.tz_convert(ATHENS)
    rng = np.random.default_rng(3)
    wave = 800 * np.sin((local.hour - 8) / 24 * 2 * np.pi)
    return pd.Series(5000 + wave + rng.normal(0, 40, len(index)), index=index)


def weather_for(target):
    names = ["temperature_2m", "relative_humidity_2m", "cloud_cover", "wind_speed_10m"]
    swing = 20 + target.toordinal() % 9
    return pd.DataFrame(float(swing), index=day_hours(target), columns=names)


class FakeSources:
    def __init__(self, known_until):
        self.all_demand = demand_between(FIRST, date(2027, 6, 30))
        self.known_until = known_until

    def demand(self, first, last):
        hours = pd.date_range(day_hours(first)[0], day_hours(last)[-1], freq="h")
        return self.all_demand[self.all_demand.index < self.known_until].reindex(hours)

    def weather(self, target):
        return weather_for(target)

    def load_forecast(self, target):
        return self.all_demand.reindex(day_hours(target)) + 100

    def wind_solar(self, target):
        return pd.DataFrame({"solar": 1.0, "wind_onshore": 2.0}, index=day_hours(target))


@pytest.fixture
def setup(tmp_path):
    folders = jobs.Folders(tmp_path / "public", tmp_path / "history")
    sources = FakeSources(pd.Timestamp("2027-06-14 06:00", tz=ATHENS))
    days = pd.date_range(FIRST, date(2027, 6, 13))
    add_weather(folders.history, {d.date(): weather_for(d.date()) for d in days})
    add_demand(
        folders.history,
        demand_between(FIRST, date(2027, 6, 12)),
        last_day=date(2027, 6, 12),
        today=date(2027, 6, 14),
    )
    rng = np.random.default_rng(0)
    seed = pd.DataFrame(
        [
            (model, day.date(), hour, rng.normal(0, 100))
            for model in ("blend", "fallback")
            for day in pd.date_range("2025-10-01", "2025-12-31")
            for hour in range(24)
        ],
        columns=["model", "date", "hour", "error"],
    )
    seed.to_csv(folders.history / jobs.SEED_ERRORS, index=False)
    return folders, sources


def test_forecast_is_saved_once_and_complete(setup):
    folders, sources = setup
    jobs.forecast(folders, sources, lambda: MORNING)
    saved = read_all(folders.public, "forecasts")
    assert list(saved) == [TARGET]
    record = saved[TARGET]
    assert record["status"] == "on time"
    assert record["version"] == "v1/2027-06"
    assert record["model"] == "blend"
    assert record["demand_until"] == "2027-06-14T03:00Z"
    assert record["weather_run"] == "2027-06-13T12:00Z"
    assert len(record["time"]) == len(record["mw"]) == 24
    assert all(lo < hi for lo, hi in zip(record["low"], record["high"], strict=True))
    assert record["band_basis"] == {"backtest_days": 90, "live_days": 0}
    before = (folders.public / "forecasts" / "2027-06-15.json").read_bytes()
    sources.all_demand += 500
    assert "already" in jobs.forecast(folders, sources, lambda: MORNING)
    assert (folders.public / "forecasts" / "2027-06-15.json").read_bytes() == before


def test_forecast_uses_nothing_after_the_cutoff(setup, tmp_path):
    folders, sources = setup
    sources.known_until = pd.Timestamp("2027-06-14 10:00", tz=ATHENS)
    after = sources.all_demand.index >= pd.Timestamp("2027-06-14 06:00", tz=ATHENS)
    sources.all_demand[after] = 99999.0
    jobs.forecast(folders, sources, lambda: MORNING)
    record = read_all(folders.public, "forecasts")[TARGET]
    assert max(record["inputs"]["demand"]) < 9000
    assert max(record["mw"]) < 9000


def test_missing_morning_waits_first_and_then_uses_the_labelled_fallback(setup):
    folders, sources = setup
    sources.known_until = pd.Timestamp("2027-06-14 02:00", tz=ATHENS)
    with pytest.raises(jobs.NotReady):
        jobs.forecast(folders, sources, lambda: MORNING)
    assert read_all(folders.public, "forecasts") == {}
    jobs.forecast(folders, sources, lambda: pd.Timestamp("2027-06-14 09:20", tz=ATHENS))
    record = read_all(folders.public, "forecasts")[TARGET]
    assert record["model"] == "fallback"
    assert record["version"] == "v1-fallback/2027-06"
    assert record["demand_until"] == "2027-06-13T21:00Z"


AT_TEN = pd.Timestamp("2027-06-14 10:00", tz=ATHENS)


def test_older_gap_in_demand_saves_nothing(setup):
    folders, sources = setup
    sources.known_until = pd.Timestamp("2027-06-13 12:00", tz=ATHENS)
    with pytest.raises(InputGap):
        jobs.forecast(folders, sources, lambda: AT_TEN)
    assert not (folders.public / "forecasts").exists()


def test_missing_weather_saves_nothing(setup):
    folders, sources = setup

    def broken(target):
        raise SourceError("no weather")

    sources.weather = broken
    with pytest.raises(SourceError):
        jobs.forecast(folders, sources, lambda: AT_TEN)
    assert not (folders.public / "forecasts").exists()


def test_status_is_taken_when_the_record_is_saved_not_when_the_job_starts(setup):
    folders, sources = setup
    times = iter([pd.Timestamp("2027-06-14 10:59", tz=ATHENS)])
    late = pd.Timestamp("2027-06-14 11:02", tz=ATHENS)
    jobs.forecast(folders, sources, lambda: next(times, late))
    assert read_all(folders.public, "forecasts")[TARGET]["status"] == "late"


def test_job_that_runs_past_midnight_saves_nothing(setup):
    folders, sources = setup
    times = iter([pd.Timestamp("2027-06-14 23:59", tz=ATHENS)])
    with pytest.raises(ValueError):
        jobs.forecast(
            folders, sources, lambda: next(times, pd.Timestamp("2027-06-15 00:01", tz=ATHENS))
        )
    assert read_all(folders.public, "forecasts") == {}


def test_live_record_cannot_start_in_the_test_year(setup):
    folders, sources = setup
    december = pd.Timestamp("2026-12-29 08:00", tz=ATHENS)
    with pytest.raises(jobs.NotLiveYet):
        jobs.forecast(folders, sources, lambda: december)


def test_model_trains_only_up_to_the_end_of_last_month(setup, monkeypatch):
    folders, sources = setup
    seen = []
    original = jobs.build_rows

    def spy(demand, weather, first, last, **options):
        seen.append(last)
        return original(demand, weather, first, last, **options)

    monkeypatch.setattr(jobs, "build_rows", spy)
    jobs.forecast(folders, sources, lambda: MORNING)
    assert seen == [date(2027, 5, 30)]


def score_later(folders, sources):
    sources.known_until = pd.Timestamp("2027-06-17 20:00", tz=ATHENS)
    return jobs.score_days(folders, sources, lambda: pd.Timestamp("2027-06-17 19:40", tz=ATHENS))


def test_snapshots_and_scoring(setup):
    folders, sources = setup
    jobs.forecast(folders, sources, lambda: MORNING)
    jobs.snapshot(folders, sources, lambda: MORNING + pd.Timedelta(hours=7))
    jobs.wind_solar(folders, sources, lambda: MORNING + pd.Timedelta(hours=12))
    assert "already" in jobs.snapshot(folders, sources, lambda: MORNING + pd.Timedelta(hours=8))
    too_early = jobs.score_days(
        folders, sources, lambda: pd.Timestamp("2027-06-16 20:00", tz=ATHENS)
    )
    assert "nothing" in too_early
    score_later(folders, sources)
    record = read_all(folders.public, "scores")[TARGET]
    assert record["scores"]["official"]["MAE"] == pytest.approx(100, abs=0.1)
    assert record["scores"]["ours"]["hours"] == 24
    summary = json.loads((folders.public / "summary.json").read_text())
    assert summary["all"]["days"] == 1
    assert summary["missed"] == ["2027-06-16", "2027-06-17"]


@pytest.mark.parametrize(
    ("job", "kind", "too_early", "ready"),
    [
        (jobs.snapshot, "official", "10:59", "11:00"),
        (jobs.wind_solar, "wind_solar", "18:59", "19:00"),
    ],
)
def test_official_forecasts_are_not_saved_before_they_are_due(setup, job, kind, too_early, ready):
    """A run delayed past midnight must not save an early version of the next day's forecast."""
    folders, sources = setup
    for time in ("00:10", too_early):
        with pytest.raises(jobs.NotReady):
            job(folders, sources, lambda time=time: pd.Timestamp(f"2027-06-14 {time}", tz=ATHENS))
    assert read_all(folders.public, kind) == {}
    job(folders, sources, lambda: pd.Timestamp(f"2027-06-14 {ready}", tz=ATHENS))
    assert list(read_all(folders.public, kind)) == [TARGET]


def test_a_day_with_a_missing_actual_hour_is_not_scored(setup):
    folders, sources = setup
    jobs.forecast(folders, sources, lambda: MORNING)
    sources.all_demand = sources.all_demand.drop(day_hours(TARGET)[3])
    assert "incomplete" in score_later(folders, sources)
    assert read_all(folders.public, "scores") == {}


def test_missing_official_snapshot_is_not_filled_in_later(setup):
    folders, sources = setup
    jobs.forecast(folders, sources, lambda: MORNING)
    score_later(folders, sources)
    record = read_all(folders.public, "scores")[TARGET]
    assert record["scores"]["official"] is None
    summary = json.loads((folders.public / "summary.json").read_text())
    assert summary["all"]["days"] == 0  # a fair comparison needs all three
    assert summary["without_official"] == 1


def test_a_day_with_an_early_official_copy_is_scored_but_left_out_of_the_averages(setup):
    folders, sources = setup
    jobs.forecast(folders, sources, lambda: MORNING)
    jobs.snapshot(folders, sources, lambda: MORNING + pd.Timedelta(hours=7))
    path = folders.public / "official" / f"{TARGET}.json"
    copy = json.loads(path.read_text())
    copy["fetched"] = "2027-06-13T22:28:19Z"  # 01:28 Athens on the day before
    path.write_text(json.dumps(copy))
    score_later(folders, sources)
    record = read_all(folders.public, "scores")[TARGET]
    assert record["official_early"] is True
    assert record["scores"]["official"] is None
    assert record["official"] == copy["mw"]  # still shown, only not compared
    assert record["scores"]["ours"]["hours"] == 24
    summary = json.loads((folders.public / "summary.json").read_text())
    assert summary["all"]["days"] == 0
    assert summary["without_official"] == 1


@pytest.mark.parametrize(
    ("kind", "fetched", "early"),
    [
        ("official", "2027-06-14T07:59:59Z", True),  # 10:59:59 Athens
        ("official", "2027-06-14T08:00:00Z", False),
        ("wind_solar", "2027-06-14T15:59:59Z", True),
        ("wind_solar", "2027-06-14T16:00:00Z", False),
        ("official", "2027-06-13T12:00:00Z", True),  # afternoon, but two days before
    ],
)
def test_which_copies_are_early(kind, fetched, early):
    assert jobs.saved_early(kind, {"target": str(TARGET), "fetched": fetched}) is early


def test_late_days_are_left_out_of_the_headline(setup):
    folders, sources = setup
    jobs.forecast(folders, sources, lambda: pd.Timestamp("2027-06-14 12:00", tz=ATHENS))
    jobs.snapshot(folders, sources, lambda: MORNING + pd.Timedelta(hours=7))
    score_later(folders, sources)
    summary = json.loads((folders.public / "summary.json").read_text())
    assert summary["late"] == 1
    assert summary["all"]["days"] == 0


def test_rehearsals_are_marked_and_never_scored(setup, tmp_path):
    folders, sources = setup
    rehearsal = jobs.Folders(tmp_path / "rehearsal", folders.history, rehearsal=True)
    jobs.forecast(rehearsal, sources, lambda: MORNING)
    assert read_all(rehearsal.public, "forecasts")[TARGET]["rehearsal"] is True
    with pytest.raises(ValueError, match="never scored"):
        jobs.score_days(rehearsal, sources, lambda: MORNING + timedelta(days=5))


@pytest.mark.parametrize(("day", "hours"), [(date(2027, 3, 28), 23), (date(2027, 10, 31), 25)])
def test_clock_change_days_all_the_way_through(tmp_path, day, hours):
    folders = jobs.Folders(tmp_path / "public", tmp_path / "history")
    sources = FakeSources(pd.Timestamp("2028-01-01", tz=ATHENS))
    first = day - timedelta(days=100)
    sources.all_demand = demand_between(first, day + timedelta(days=3))
    before = pd.date_range(first, day - timedelta(days=1))
    add_weather(folders.history, {d.date(): weather_for(d.date()) for d in before})
    known = sources.demand(first, day - timedelta(days=2))
    add_demand(folders.history, known, last_day=day - timedelta(days=2), today=day)
    pd.DataFrame(
        [
            ("blend", d.date(), h, float(h))
            for d in pd.date_range("2025-10-01", "2025-12-31")
            for h in range(24)
        ],
        columns=["model", "date", "hour", "error"],
    ).to_csv(folders.history / jobs.SEED_ERRORS, index=False)
    now = pd.Timestamp(day - timedelta(days=1)).tz_localize(ATHENS) + pd.Timedelta(hours=8)
    jobs.forecast(folders, sources, lambda: now)
    jobs.snapshot(folders, sources, lambda: now + pd.Timedelta(hours=6))
    jobs.score_days(folders, sources, lambda: now + pd.Timedelta(days=3, hours=6))
    assert len(read_all(folders.public, "forecasts")[day]["mw"]) == hours
    assert read_all(folders.public, "scores")[day]["scores"]["ours"]["hours"] == hours


def test_history_grows_by_complete_days(setup):
    folders, sources = setup
    jobs.forecast(folders, sources, lambda: MORNING)
    assert read_demand(folders.history).index[-1].tz_convert(ATHENS).date() == date(2027, 6, 13)
