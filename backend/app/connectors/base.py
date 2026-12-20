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
    # Set when the connector deliberately fetched only recent history (an incremental update).
    # Stored dates before this are not "missing from the source"; they simply were not asked for.
    window_start: dt.date | None = None


@dataclass
class Place:
    """One place found in a geographic panel (see catalog/panels.yaml)."""
    series_id: str  # what to pass to fetch() for this place
    code: str  # platform geography code, e.g. US-CA, MSA-31080
    name: str
    level: str  # country | state | metro | metro_division
    parent: str | None = None  # e.g. the metro area a metropolitan division belongs to


class Connector(Protocol):
    source_code: str

    def fetch(
        self, series_id: str, *, vintages: bool = False, with_publisher: bool = False,
        have_until: dt.date | None = None,
    ) -> FetchResult:
        """``have_until`` is the latest date already stored; a connector may use it to fetch
        only recent history (and must then set ``FetchResult.window_start``)."""
        ...

    # Optional for panel sources: ``discover(spec, level) -> list[Place]``, and
    # ``prefetch_panels(list[tuple[spec, level]])`` to batch the downloads.
    # Optional: ``prefetch(requests: list[tuple[str, dt.date | None]], vintages: bool)`` lets a
    # connector batch many series into few requests (BLS takes 50 series per query).
