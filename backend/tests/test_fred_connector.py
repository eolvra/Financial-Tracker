import datetime as dt

import httpx
import pytest

from app.connectors.base import ConnectorError, ConnectorNotConfigured, RawObservation
from app.connectors.fred import FredConnector, merge_vintage_windows

SERIES = {"seriess": [{"id": "UNRATE", "title": "Unemployment Rate", "units": "Percent", "units_short": "%",
                       "frequency": "Monthly", "frequency_short": "M", "seasonal_adjustment": "Seasonally Adjusted",
                       "last_updated": "2024-11-01 07:48:03-05", "observation_start": "1948-01-01",
                       "observation_end": "2024-10-01", "notes": "test fixture"}]}


def obs_page(rows, count, offset):
    return {"count": count, "offset": offset, "observations": [
        {"realtime_start": "2024-11-01", "realtime_end": "2024-11-01", "date": d, "value": v} for d, v in rows]}


def make(handler):
    return FredConnector(api_key="test", client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_parses_metadata_and_missing_values():
    def handler(req: httpx.Request):
        if req.url.path.endswith("/series"):
            return httpx.Response(200, json=SERIES)
        return httpx.Response(200, json=obs_page([("2024-08-01", "4.2"), ("2024-09-01", "."), ("2024-10-01", "4.1")], 3, 0))

    res = make(handler).fetch("UNRATE")
    assert res.metadata.units == "Percent"
    assert res.metadata.frequency_short == "m"
    assert res.metadata.last_updated == dt.datetime(2024, 11, 1, 7, 48, 3, tzinfo=dt.timezone(dt.timedelta(hours=-5)))
    assert [o.value for o in res.observations] == [4.2, None, 4.1]  # "." kept as an explicit gap


def test_paginates():
    calls = []

    def handler(req: httpx.Request):
        if req.url.path.endswith("/series"):
            return httpx.Response(200, json=SERIES)
        off = int(req.url.params["offset"])
        calls.append(off)
        rows = [("2024-01-01", "1")] if off == 0 else [("2024-02-01", "2")]
        return httpx.Response(200, json=obs_page(rows, 2, off))

    res = make(handler).fetch("UNRATE")
    assert calls == [0, 1]
    assert len(res.observations) == 2


def test_error_message_surfaces():
    def handler(req):
        return httpx.Response(400, json={"error_code": 400, "error_message": "Bad Request.  The series does not exist."})

    with pytest.raises(ConnectorError, match="does not exist"):
        make(handler).fetch("NOPE")


def test_missing_api_key():
    with pytest.raises(ConnectorNotConfigured):
        FredConnector(api_key="").fetch("UNRATE")


def test_retries_then_succeeds(monkeypatch):
    monkeypatch.setattr("app.connectors.fred.time.sleep", lambda s: None)
    n = {"i": 0}

    def handler(req):
        n["i"] += 1
        if n["i"] == 1:
            return httpx.Response(503)
        if req.url.path.endswith("/series"):
            return httpx.Response(200, json=SERIES)
        return httpx.Response(200, json=obs_page([("2024-01-01", "1")], 1, 0))

    assert len(make(handler).fetch("UNRATE").observations) == 1


def test_merge_vintage_windows_joins_chunk_boundaries():
    d = dt.date(2020, 1, 1)
    rows = [
        RawObservation(d, 3.5, dt.date(2020, 2, 7), dt.date(2024, 12, 31)),
        RawObservation(d, 3.5, dt.date(2025, 1, 1), dt.date(2025, 3, 1)),
        RawObservation(d, 3.6, dt.date(2025, 3, 2), dt.date(9999, 12, 31)),
    ]
    out = merge_vintage_windows(rows)
    assert [(r.value, r.realtime_start, r.realtime_end) for r in out] == [
        (3.5, dt.date(2020, 2, 7), dt.date(2025, 3, 1)),
        (3.6, dt.date(2025, 3, 2), dt.date(9999, 12, 31)),
    ]


def test_publisher_lookup():
    def handler(req: httpx.Request):
        p = req.url.path
        if p.endswith("/series"):
            return httpx.Response(200, json=SERIES)
        if p.endswith("/series/release"):
            return httpx.Response(200, json={"releases": [{"id": 50, "name": "Employment Situation"}]})
        if p.endswith("/release/sources"):
            return httpx.Response(200, json={"sources": [{"id": 22, "name": "U.S. Bureau of Labor Statistics"}]})
        return httpx.Response(200, json=obs_page([("2024-01-01", "1")], 1, 0))

    res = make(handler).fetch("UNRATE", with_publisher=True)
    assert res.metadata.publisher == "U.S. Bureau of Labor Statistics"
    assert res.metadata.release_name == "Employment Situation"
