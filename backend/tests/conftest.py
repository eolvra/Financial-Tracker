"""Test fixtures.

Tests run against a separate PostgreSQL database (TEST_DATABASE_URL, default
postgresql+psycopg://fip:fip@localhost:5432/fip_test). Observations used in tests are
TEST FIXTURES shaped like FRED responses - they are never written to the real database.
"""
from __future__ import annotations

import datetime as dt
import os

import pytest
from sqlalchemy import create_engine, text

from app.connectors.base import FetchResult, RawObservation, SeriesMetadata
from app.db import Base, SessionLocal, set_engine

TEST_DB = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://fip:fip@localhost:5432/fip_test")


@pytest.fixture(scope="session")
def engine():
    eng = create_engine(TEST_DB, future=True)
    import app.models  # noqa: F401

    with eng.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public;"))
    Base.metadata.create_all(eng)
    set_engine(eng)
    yield eng
    eng.dispose()


@pytest.fixture()
def db(engine):
    with engine.begin() as c:
        tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
        c.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
    s = SessionLocal()
    from app.catalog import sync_catalog

    sync_catalog(s)
    s.commit()
    yield s
    s.close()


class FakeConnector:
    """Returns pre-programmed FetchResults per series id (test fixture only)."""

    source_code = "fred"

    def __init__(self, data: dict[str, FetchResult | Exception]):
        self.data = data
        self.calls: list[tuple[str, bool]] = []

    def fetch(self, series_id: str, *, vintages: bool = False, with_publisher: bool = False, have_until=None) -> FetchResult:
        self.calls.append((series_id, vintages))
        v = self.data.get(series_id)
        if v is None:
            from app.connectors.base import ConnectorError

            raise ConnectorError(f"Bad Request. The series does not exist. ({series_id})")
        if isinstance(v, Exception):
            raise v
        return v


def monthly(start: str, values: list[float | None], **meta) -> FetchResult:
    d = dt.date.fromisoformat(start)
    rows = []
    for v in values:
        rows.append(RawObservation(d, v))
        d = dt.date(d.year + (d.month // 12), d.month % 12 + 1, 1)
    md = SeriesMetadata(title="test", units=meta.get("units", "Percent"), frequency="Monthly", frequency_short="M",
                        seasonal_adjustment="Seasonally Adjusted")
    return FetchResult(md, rows)


def daily(start: str, values: list[float | None], units: str = "Percent") -> FetchResult:
    d = dt.date.fromisoformat(start)
    rows = []
    for v in values:
        while d.weekday() >= 5:
            d += dt.timedelta(days=1)
        rows.append(RawObservation(d, v))
        d += dt.timedelta(days=1)
    md = SeriesMetadata(title="test", units=units, frequency="Daily", frequency_short="D",
                        seasonal_adjustment="Not Seasonally Adjusted")
    return FetchResult(md, rows)
