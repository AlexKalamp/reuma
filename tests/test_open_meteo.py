import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest

from reuma.sources import SourceError
from reuma.sources.open_meteo import CITIES, VARIABLES, RunNotAvailable, fetch_run

# Weather data by Open-Meteo.com (CC BY 4.0), recorded 2026-12-24.
RECORDED = Path(__file__).parent / "fixtures" / "open_meteo_run_20250701T18.json"
RUN = datetime(2025, 7, 1, 18, tzinfo=UTC)


class FakeResponse:
    def __init__(self, status_code, payload):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


class FakeSession:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params, timeout):
        self.calls.append(params)
        return self.responses.pop(0)


@pytest.fixture
def recorded():
    return json.loads(RECORDED.read_text())


def test_returns_every_city_and_hour(recorded):
    frame = fetch_run(RUN, session=FakeSession(FakeResponse(200, recorded)), days=3)
    assert list(frame.columns) == list(VARIABLES)
    assert frame.index.names == ["city", "time"]
    assert set(frame.index.get_level_values("city")) == set(CITIES)
    assert len(frame) == 5 * 72
    assert frame.loc[("athens", pd.Timestamp("2025-07-01 18:00", tz="UTC"))].notna().all()


def test_asks_for_exactly_the_requested_run_in_utc(recorded):
    session = FakeSession(FakeResponse(200, recorded))
    fetch_run(RUN, session=session, days=3)
    assert session.calls[0]["run"] == "2025-07-01T18:00"
    assert session.calls[0]["timezone"] == "GMT"
    assert session.calls[0]["models"] == "ecmwf_ifs"


def test_missing_run_is_not_replaced_by_another():
    reply = FakeResponse(
        400, {"error": True, "reason": "The requested model run is not available."}
    )
    with pytest.raises(RunNotAvailable):
        fetch_run(RUN, session=FakeSession(reply))


def test_missing_values_raise(recorded):
    recorded[2]["hourly"]["temperature_2m"][5] = None
    with pytest.raises(SourceError, match="missing values"):
        fetch_run(RUN, session=FakeSession(FakeResponse(200, recorded)), days=3)


def test_wrong_number_of_cities_raises(recorded):
    with pytest.raises(SourceError, match="cities"):
        fetch_run(RUN, session=FakeSession(FakeResponse(200, recorded[:4])), days=3)


def test_other_errors_raise():
    reply = FakeResponse(500, {"error": True, "reason": "server error"})
    with pytest.raises(SourceError, match="500"):
        fetch_run(RUN, session=FakeSession(reply))


def test_rate_limit_is_retried(recorded):
    waits = []
    session = FakeSession(FakeResponse(429, {"error": True}), FakeResponse(200, recorded))
    fetch_run(RUN, session=session, days=3, sleep=waits.append)
    assert len(session.calls) == 2
    assert len(waits) == 1


def test_naive_run_time_is_rejected():
    with pytest.raises(ValueError, match="UTC"):
        fetch_run(datetime(2025, 7, 1, 18), session=FakeSession())  # noqa: DTZ001


def test_waits_outlast_the_one_minute_limit_then_fail_loudly():
    waits = []
    session = FakeSession(*[FakeResponse(429, {"error": True, "reason": "limit"})] * 5)
    with pytest.raises(SourceError, match="429"):
        fetch_run(RUN, session=session, sleep=waits.append)
    assert sum(waits) > 60
