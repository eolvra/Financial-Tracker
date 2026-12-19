"""Connector interface. Each data provider implements one connector.

A connector only *fetches*: it returns raw observations plus the source's own
metadata. Storage, revision tracking and validation live in ``app.pipeline`` so every
source gets the same audit trail.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field
from typing import Protocol


class ConnectorError(Exception):
    """Raised for any failure talking to a data source. The message is logged verbatim."""


class ConnectorNotConfigured(ConnectorError):
    """Raised when a required API key or setting is missing."""


@dataclass
class RawObservation:
    date: dt.date
    value: float | None  # None = the source reports no value for this date
    realtime_start: dt.date | None = None
    realtime_end: dt.date | None = None


@dataclass
class SeriesMetadata:
    title: str | None = None
    units: str | None = None
    units_short: str | None = None
    frequency: str | None = None
    frequency_short: str | None = None
    seasonal_adjustment: str | None = None
    last_updated: dt.datetime | None = None
    notes: str | None = None
    observation_start: dt.date | None = None
    observation_end: dt.date | None = None
    publisher: str | None = None
    release_name: str | None = None


@dataclass
class FetchResult:
    metadata: SeriesMetadata
    observations: list[RawObservation] = field(default_factory=list)
    is_vintage_history: bool = False  # True when realtime windows come from the source (ALFRED)


class Connector(Protocol):
    source_code: str

    def fetch(self, series_id: str, *, vintages: bool = False, with_publisher: bool = False) -> FetchResult: ...
