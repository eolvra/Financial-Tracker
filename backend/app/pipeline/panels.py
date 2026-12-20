"""Refresh geographic panels (catalog/panels.yaml).

For each panel the connector lists the places it has data for; each place gets (or keeps)
its own indicator row, ``<panel key>:<geography code>``, which is then ingested exactly
like a catalog indicator (revision tracking, validation, status). Panel indicators have
``panel_key`` set and no dashboards, so they stay out of the national pages.
"""
from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Iterable

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.catalog import FREQUENCY_NAMES, PanelDef, load_panels
from app.connectors import get_connector
from app.connectors.base import Place
from app.logging_setup import redact
from app.models import DataSource, Geography, Indicator, QualityStatus, RefreshLog, RefreshRun
from app.pipeline.ingest import ConnectorFactory, ingest_indicator

log = logging.getLogger(__name__)


def ensure_geography(session: Session, place: Place, parent: str | None = None) -> None:
    row = session.scalar(select(Geography).where(Geography.code == place.code))
    if row is None:
        usd = place.level != "country" or place.code == "US"  # U.S. places; other countries' currency unknown here
        row = Geography(code=place.code, name=place.name, level=place.level, parent_code=place.parent or parent,
                        currency_code="USD" if usd else None)
        session.add(row)
    elif place.level != "country":
        row.name, row.level = place.name, place.level
        if place.parent:
            row.parent_code = place.parent  # e.g. a metropolitan division's metro area


def ensure_indicator(session: Session, panel: PanelDef, place: Place, source: DataSource) -> Indicator:
    key = panel.indicator_key(place.code)
    ind = session.scalar(select(Indicator).where(Indicator.key == key))
    if ind is None:
        ind = Indicator(key=key, units=panel.units, frequency=FREQUENCY_NAMES[panel.frequency],
                        quality_status=QualityStatus.not_loaded, quality_notes="Not yet loaded.")
        session.add(ind)
    ind.name = f"{panel.name} - {place.name}"
    ind.panel_key = panel.key
    ind.source = source
    ind.source_series_id = place.series_id
    ind.geography_code = place.code
    ind.dashboards = []
    ind.category = f"local_{panel.metric}"
    ind.units_short = panel.units_short
    ind.description = panel.description
    ind.limitations = panel.limitations
    ind.catalog_available = True
    return ind


def run_panels(
    session: Session,
    *,
    keys: Iterable[str] | None = None,
    trigger: str = "cli",
    connector_factory: ConnectorFactory | None = None,
    now: dt.datetime | None = None,
) -> RefreshRun:
    now = now or dt.datetime.now(dt.UTC)
    factory = connector_factory or get_connector
    # One local refresh at a time (the worker also runs one on first start). The lock is held
    # on its own connection so the session's commits cannot release it.
    lock = None
    bind = session.get_bind()
    if bind.dialect.name == "postgresql":
        lock = bind.connect()
        if not lock.execute(text("SELECT pg_try_advisory_lock(424242)")).scalar():
            lock.close()
            raise RuntimeError("Another state/metro refresh is already running (the worker loads this data on "
                               "first start). Wait for it to finish; see `docker compose logs -f worker`.")
    try:
        return _run_panels(session, keys=keys, trigger=trigger, factory=factory, now=now)
    finally:
        if lock is not None:
            lock.execute(text("SELECT pg_advisory_unlock(424242)"))
            lock.close()


def _run_panels(session: Session, *, keys, trigger: str, factory, now: dt.datetime) -> RefreshRun:
    panels = [p for k, p in load_panels().items() if not keys or k in set(keys)]
    run = RefreshRun(trigger=trigger, mode="panels", started_at=now)
    session.add(run)
    session.commit()
    connectors: dict[str, object] = {}
    by_source: dict[str, list[PanelDef]] = {}
    for p in panels:
        by_source.setdefault(p.source, []).append(p)
    for code, ps in by_source.items():
        try:
            conn = connectors[code] = factory(code)
            if hasattr(conn, "prefetch_panels"):
                conn.prefetch_panels([(p.spec, p.level) for p in ps])
        except Exception as exc:  # noqa: BLE001 - reported per panel below
            log.warning("Panel source %s not usable: %s", code, redact(str(exc)))
            connectors[code] = exc
    for panel in panels:
        conn = connectors.get(panel.source)
        source = session.scalar(select(DataSource).where(DataSource.code == panel.source))
        try:
            if isinstance(conn, Exception):
                raise conn
            places = conn.discover(panel.spec, panel.level)
        except Exception as exc:  # noqa: BLE001
            msg = redact(f"{type(exc).__name__}: {exc}")
            log.warning("Panel %s failed: %s", panel.key, msg)
            run.indicators_attempted += 1
            run.indicators_failed += 1
            run.message = ((run.message or "") + f"{panel.key}: {msg}\n")[:4000]
            session.commit()
            continue
        # Places the source no longer publishes (e.g. metro divisions that were redrawn) keep
        # their stored history but are hidden from the location pages.
        found = {p.code for p in places}
        for old in session.scalars(select(Indicator).where(Indicator.panel_key == panel.key, Indicator.catalog_available.is_(True))):
            if old.geography_code not in found:
                old.catalog_available = False
                old.quality_notes = "No longer published by the source for this place (e.g. boundaries redrawn); history kept."
        session.commit()
        for place in places:
            ensure_geography(session, place, parent="US" if place.level != "country" else None)
            ind = ensure_indicator(session, panel, place, source)
            session.commit()
            run.indicators_attempted += 1
            entry: RefreshLog = ingest_indicator(session, ind, run, conn, vintages=False, now=now)
            if entry.status == "success":
                run.indicators_succeeded += 1
            else:
                run.indicators_failed += 1
            session.commit()
        log.info("Panel %s: %d places", panel.key, len(places))
    run.finished_at = dt.datetime.now(dt.UTC)
    if run.indicators_attempted == 0:
        run.status = "success"
    elif run.indicators_failed == 0:
        run.status = "success"
    elif run.indicators_succeeded == 0:
        run.status = "failed"
    else:
        run.status = "partial"
    session.commit()
    log.info("Local refresh %s: %d ok, %d failed", run.id, run.indicators_succeeded, run.indicators_failed)
    return run
