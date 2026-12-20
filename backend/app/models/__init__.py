"""Database models.

Design notes (see ARCHITECTURE.md for the full picture):

* ``DataSource``      - a data provider (FRED, BLS, BEA, Census, World Bank ...).
* ``Geography``       - United States, a state, a metro area, a county or a country.
* ``Indicator``       - one measurable series from one source for one geography.
* ``Observation``     - one value for one date, *bitemporal*: ``realtime_start`` and
                        ``realtime_end`` record when that value was the published value.
                        Revisions never overwrite history; the old row is closed and a
                        new row is opened. The current value has realtime_end = 9999-12-31.
* ``RefreshRun`` / ``RefreshLog`` - audit trail of every pipeline run, per indicator.
* ``DataQualityIssue`` - validation findings (duplicates, gaps, outliers, staleness ...).
* ``Watchlist`` / ``WatchlistItem`` - personal watchlists.
"""
from __future__ import annotations

import datetime as dt
import enum

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

# FRED/ALFRED convention for "still the current value".
OPEN_END = dt.date(9999, 12, 31)


class ValueType(str, enum.Enum):
    """What kind of number an observation is. Never mixed without a label."""

    actual = "actual"            # an official published observation
    estimate = "estimate"        # published by the source, but flagged as an estimate
    forecast = "forecast"        # a source's forward-looking projection
    derived = "derived"          # calculated by this platform from actual data
    hypothetical = "hypothetical"  # user scenario output; never stored as history


class QualityStatus(str, enum.Enum):
    current = "current"
    delayed = "delayed"
    stale = "stale"
    under_revision = "under_revision"
    unavailable = "unavailable"
    estimated = "estimated"
    not_loaded = "not_loaded"    # in the catalog but never successfully ingested


class IntegrationStatus(str, enum.Enum):
    integrated = "integrated"
    planned = "planned"


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    organization: Mapped[str] = mapped_column(String(200))
    homepage_url: Mapped[str | None] = mapped_column(String(500))
    api_docs_url: Mapped[str | None] = mapped_column(String(500))
    requires_api_key: Mapped[bool] = mapped_column(Boolean, default=False)
    integration_status: Mapped[IntegrationStatus] = mapped_column(
        Enum(IntegrationStatus, name="integration_status"), default=IntegrationStatus.planned
    )
    notes: Mapped[str | None] = mapped_column(Text)

    indicators: Mapped[list[Indicator]] = relationship(back_populates="source")


class Geography(Base):
    __tablename__ = "geographies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    # US, US-CA, MSA-31080, FIPS-06037, or ISO 3166 alpha-3 for countries (CHN, GBR, EMU ...)
    code: Mapped[str] = mapped_column(String(32), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    level: Mapped[str] = mapped_column(String(32))  # country | state | metro | county | region
    parent_code: Mapped[str | None] = mapped_column(String(32))
    currency_code: Mapped[str | None] = mapped_column(String(8))


class Indicator(Base):
    __tablename__ = "indicators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(100), unique=True)  # stable internal id
    name: Mapped[str] = mapped_column(String(300))
    source_id: Mapped[int] = mapped_column(ForeignKey("data_sources.id"))
    source_series_id: Mapped[str | None] = mapped_column(String(500))  # FRED/BLS ID or a spec (see connectors/spec.py)
    source_url: Mapped[str | None] = mapped_column(String(500))
    # Original publisher when the source is an aggregator (e.g. "U.S. Bureau of Labor
    # Statistics" for a FRED series), plus the release it belongs to.
    publisher: Mapped[str | None] = mapped_column(String(300))
    release_name: Mapped[str | None] = mapped_column(String(300))
    geography_code: Mapped[str] = mapped_column(String(32), default="US")
    # Set for indicators generated from a geographic panel (one per place, e.g.
    # "hpi_state:US-CA"). NULL for catalog indicators. See catalog/panels.yaml.
    panel_key: Mapped[str | None] = mapped_column(String(100), index=True)

    # Catalog placement
    dashboards: Mapped[list[str]] = mapped_column(JSONB, default=list)
    category: Mapped[str | None] = mapped_column(String(100))

    # Descriptive metadata. Catalog values first; replaced with the source's own
    # metadata when an ingest succeeds (source_* fields keep the raw source text).
    units: Mapped[str | None] = mapped_column(String(200))
    units_short: Mapped[str | None] = mapped_column(String(50))
    frequency: Mapped[str | None] = mapped_column(String(50))
    seasonal_adjustment: Mapped[str | None] = mapped_column(String(100))
    value_type: Mapped[ValueType] = mapped_column(
        Enum(ValueType, name="value_type"), default=ValueType.actual
    )
    description: Mapped[str | None] = mapped_column(Text)
    why_it_matters: Mapped[str | None] = mapped_column(Text)
    limitations: Mapped[str | None] = mapped_column(Text)
    source_notes: Mapped[str | None] = mapped_column(Text)
    track_vintages: Mapped[bool] = mapped_column(Boolean, default=False)
    # Catalog may mark an indicator as known-unavailable from free sources.
    catalog_available: Mapped[bool] = mapped_column(Boolean, default=True)
    unavailable_reason: Mapped[str | None] = mapped_column(Text)

    # Freshness / audit
    source_last_updated: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_retrieved_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_successful_update: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    first_observation_date: Mapped[dt.date | None] = mapped_column(Date)
    last_observation_date: Mapped[dt.date | None] = mapped_column(Date)
    last_revision_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    quality_status: Mapped[QualityStatus] = mapped_column(
        Enum(QualityStatus, name="quality_status"), default=QualityStatus.not_loaded
    )
    quality_notes: Mapped[str | None] = mapped_column(Text)

    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    source: Mapped[DataSource] = relationship(back_populates="indicators")


class Observation(Base):
    __tablename__ = "observations"
    __table_args__ = (
        UniqueConstraint("indicator_id", "date", "realtime_start", name="uq_obs_vintage"),
        Index("ix_obs_current", "indicator_id", "realtime_end", "date"),
    )

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    indicator_id: Mapped[int] = mapped_column(ForeignKey("indicators.id", ondelete="CASCADE"))
    date: Mapped[dt.date] = mapped_column(Date)
    # NULL value = the source explicitly reported "no value" for this date (FRED "."). It is
    # stored so gaps are visible, never interpolated.
    value: Mapped[float | None] = mapped_column(Float)
    realtime_start: Mapped[dt.date] = mapped_column(Date)
    realtime_end: Mapped[dt.date] = mapped_column(Date, default=OPEN_END)
    value_type: Mapped[ValueType] = mapped_column(
        Enum(ValueType, name="value_type"), default=ValueType.actual
    )
    retrieved_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    refresh_run_id: Mapped[int | None] = mapped_column(ForeignKey("refresh_runs.id", ondelete="SET NULL"))


class RefreshRun(Base):
    __tablename__ = "refresh_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trigger: Mapped[str] = mapped_column(String(32))  # scheduled | manual | cli | api
    mode: Mapped[str] = mapped_column(String(32), default="latest")  # latest | vintages
    started_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(32), default="running")  # running|success|partial|failed
    indicators_attempted: Mapped[int] = mapped_column(Integer, default=0)
    indicators_succeeded: Mapped[int] = mapped_column(Integer, default=0)
    indicators_failed: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(Text)

    logs: Mapped[list[RefreshLog]] = relationship(back_populates="run", cascade="all, delete-orphan")


class RefreshLog(Base):
    __tablename__ = "refresh_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("refresh_runs.id", ondelete="CASCADE"))
    indicator_id: Mapped[int] = mapped_column(ForeignKey("indicators.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(32))  # success | failed | skipped
    rows_received: Mapped[int] = mapped_column(Integer, default=0)
    rows_inserted: Mapped[int] = mapped_column(Integer, default=0)
    rows_revised: Mapped[int] = mapped_column(Integer, default=0)
    rows_unchanged: Mapped[int] = mapped_column(Integer, default=0)
    error: Mapped[str | None] = mapped_column(Text)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    run: Mapped[RefreshRun] = relationship(back_populates="logs")
    indicator: Mapped[Indicator] = relationship()


class DataQualityIssue(Base):
    __tablename__ = "data_quality_issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    indicator_id: Mapped[int] = mapped_column(ForeignKey("indicators.id", ondelete="CASCADE"))
    run_id: Mapped[int | None] = mapped_column(ForeignKey("refresh_runs.id", ondelete="SET NULL"))
    # duplicate | missing_value | gap | outlier | unexpected_value | stale | revision |
    # metadata_mismatch | source_error
    check: Mapped[str] = mapped_column(String(50))
    severity: Mapped[str] = mapped_column(String(16))  # info | warning | error
    observation_date: Mapped[dt.date | None] = mapped_column(Date)
    detail: Mapped[str] = mapped_column(Text)
    context: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    resolved: Mapped[bool] = mapped_column(Boolean, default=False)

    indicator: Mapped[Indicator] = relationship()


class Watchlist(Base):
    __tablename__ = "watchlists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    items: Mapped[list[WatchlistItem]] = relationship(
        back_populates="watchlist", cascade="all, delete-orphan", order_by="WatchlistItem.position"
    )


class WatchlistItem(Base):
    __tablename__ = "watchlist_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    watchlist_id: Mapped[int] = mapped_column(ForeignKey("watchlists.id", ondelete="CASCADE"))
    # stock | etf | index | commodity | rate | fx | indicator
    asset_type: Mapped[str] = mapped_column(String(32))
    symbol: Mapped[str] = mapped_column(String(50))
    label: Mapped[str | None] = mapped_column(String(200))
    # When the item maps to a catalog indicator (e.g. the S&P 500 or WTI oil) its data
    # comes from there. Individual stocks/ETFs need a price source (not yet integrated).
    indicator_id: Mapped[int | None] = mapped_column(ForeignKey("indicators.id", ondelete="SET NULL"))
    notes: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, default=0)
    added_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    watchlist: Mapped[Watchlist] = relationship(back_populates="items")
    indicator: Mapped[Indicator | None] = relationship()


__all__ = [
    "OPEN_END",
    "DataQualityIssue",
    "DataSource",
    "Geography",
    "Indicator",
    "IntegrationStatus",
    "Observation",
    "QualityStatus",
    "RefreshLog",
    "RefreshRun",
    "ValueType",
    "Watchlist",
    "WatchlistItem",
]
