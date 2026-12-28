from datetime import UTC, datetime

import pytest
import requests

from reuma.sources import SourceError
from reuma.sources.entsoe import NoData, fetch, parse

TOKEN = "secret-token-123"
START, END = datetime(2025, 1, 1, tzinfo=UTC), datetime(2025, 1, 2, tzinfo=UTC)
NS = 'xmlns="urn:iec62325.351:tc57wg16:451-6:generationloaddocument:3:0"'


def period(start, end, resolution, points):
    body = "".join(
        f"<Point><position>{p}</position><quantity>{q}</quantity></Point>" for p, q in points
    )
    return (
        f"<Period><timeInterval><start>{start}</start><end>{end}</end></timeInterval>"
        f"<resolution>{resolution}</resolution>{body}</Period>"
    )


def document(*periods, curve="A03", psr="", unit="MAW"):
    kind = f"<MktPSRType><psrType>{psr}</psrType></MktPSRType>" if psr else ""
    series = "".join(
        f"<TimeSeries><quantity_Measure_Unit.name>{unit}</quantity_Measure_Unit.name>"
        f"<curveType>{curve}</curveType>{kind}{p}</TimeSeries>"
        for p in periods
    )
    return f"<GL_MarketDocument {NS}>{series}</GL_MarketDocument>"


def acknowledgement(text):
    return (
        '<Acknowledgement_MarketDocument xmlns="urn:x"><Reason><code>999</code>'
        f"<text>{text}</text></Reason></Acknowledgement_MarketDocument>"
    )


class FakeSession:
    def __init__(self, *replies):
        self.replies, self.calls = list(replies), []

    def get(self, url, params, timeout):
        self.calls.append(params)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        response = requests.Response()
        response.status_code, response._content = reply[0], reply[1].encode()
        return response


def test_left_out_values_repeat_the_previous_one():
    xml = document(period("2025-01-01T00:00Z", "2025-01-01T05:00Z", "PT60M", [(1, 10), (4, 20)]))
    frame = parse(xml)
    assert list(frame["mw"]) == [10, 10, 10, 20, 20]
    assert str(frame["time"].iloc[-1]) == "2025-01-01 04:00:00+00:00"


def test_gap_between_periods_stays_a_gap():
    xml = document(
        period("2025-01-01T00:00Z", "2025-01-01T01:00Z", "PT60M", [(1, 10)]),
        period("2025-01-01T03:00Z", "2025-01-01T04:00Z", "PT60M", [(1, 20)]),
    )
    assert list(parse(xml)["time"].dt.hour) == [0, 3]


def test_uncompressed_series_with_a_hole_is_not_filled():
    xml = document(
        period("2025-01-01T00:00Z", "2025-01-01T03:00Z", "PT60M", [(1, 10), (3, 20)]), curve="A01"
    )
    assert list(parse(xml)["time"].dt.hour) == [0, 2]


def test_missing_first_value_is_an_error():
    xml = document(period("2025-01-01T00:00Z", "2025-01-01T03:00Z", "PT60M", [(2, 10)]))
    with pytest.raises(SourceError, match="first value"):
        parse(xml)


def test_position_outside_the_period_is_an_error():
    xml = document(period("2025-01-01T00:00Z", "2025-01-01T01:00Z", "PT60M", [(1, 10), (2, 11)]))
    with pytest.raises(SourceError, match="position"):
        parse(xml)


@pytest.mark.parametrize("change", [{"unit": "KWH"}, {"curve": "A02"}])
def test_unexpected_unit_or_curve_is_an_error(change):
    with pytest.raises(SourceError):
        parse(
            document(period("2025-01-01T00:00Z", "2025-01-01T01:00Z", "PT60M", [(1, 1)]), **change)
        )


def test_quarter_hours_and_source_type_are_kept():
    xml = document(period("2025-01-01T00:00Z", "2025-01-01T01:00Z", "PT15M", [(1, 4)]), psr="B16")
    frame = parse(xml)
    assert list(frame["minutes"]) == [15] * 4
    assert set(frame["series"]) == {"solar"}


def test_no_data_reply_raises():
    session = FakeSession((200, acknowledgement("No matching data found")))
    with pytest.raises(NoData, match="No matching data"):
        fetch("load", START, END, token=TOKEN, session=session)


def test_token_never_appears_in_errors():
    leaks = [
        (401, acknowledgement(f"bad securityToken={TOKEN}")),
        (400, f"<html>{TOKEN}</html>"),
        requests.ConnectionError(f"https://x/api?securityToken={TOKEN}"),
    ]
    for leak in leaks:
        session = FakeSession(*[leak] * 5)
        with pytest.raises(SourceError) as error:
            fetch("load", START, END, token=TOKEN, session=session, sleep=lambda s: None)
        assert TOKEN not in str(error.value)
        assert error.value.__context__ is None  # a traceback would print the original error


def test_temporary_failures_are_retried():
    good = document(period("2025-01-01T00:00Z", "2025-01-01T01:00Z", "PT60M", [(1, 1)]))
    session, waits = FakeSession((503, ""), (429, ""), (200, good)), []
    assert "TimeSeries" in fetch(
        "load", START, END, token=TOKEN, session=session, sleep=waits.append
    )
    assert len(waits) == 2


def test_empty_token_is_refused():
    with pytest.raises(SourceError, match="ENTSOE_API_TOKEN"):
        fetch("load", START, END, token="", session=FakeSession())
