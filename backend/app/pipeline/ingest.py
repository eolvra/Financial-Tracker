"""Ingestion pipeline: fetch -> store (with revision tracking) -> validate -> status.

Two modes:

* ``latest``   - fetch the currently published values. New dates are inserted; a changed
                 value closes the old row (realtime_end = yesterday) and opens a new one,
                 so revisions are preserved. Dates the source no longer serves (for
                 example the S&P 500 on FRED, which only shows ~10 years) are *kept*.
* ``vintages`` - fetch the complete ALFRED vintage history for indicators marked
                 ``vintages: true`` and replace the platform-observed rows for the dates
                 ALFRED covers with the authoritative point-in-time record.
"""
from __future__ import annotations

import datetime as dt
import logging
import time
from collections.abc import Callable, Iterable

import pandas as pd
from sqlalchemy import delete, insert, select, update
from sqlalchemy.orm import Session

from app.catalog import load_indicators
from app.connectors import ConnectorError, get_connector
from app.connectors.base import Connector, FetchResult, RawObservation
from app.models import (
    OPEN_END,
    DataQualityIssue,
    Indicator,
    Observation,
    RefreshLog,
    RefreshRun,
    ValueType,
)
from app.pipeline.status import compute_status
from app.pipeline.validate import Finding, metadata_mismatch, run_checks
from app.logging_setup import redact

log = logging.getLogger(__name__)

ConnectorFactory = Callable[[str], Connector]


def _same(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def _dedupe(rows: list[RawObservation], vintage: bool) -> list[RawObservation]:
    out: dict[tuple, RawObservation] = {}
    for r in rows:
        out[(r.date, r.realtime_start) if vintage else (r.date,)] = r
    return list(out.values())


def store_latest(
    session: Session, ind: Indicator, rows: list[RawObservation], run_id: int | None, today: dt.date,
    window_start: dt.date | None = None,
) -> dict[str, int]:
    counts = {"inserted": 0, "revised": 0, "unchanged": 0, "retained": 0}
    existing = {
        o.date: o
        for o in session.scalars(
            select(Observation).where(Observation.indicator_id == ind.id, Observation.realtime_end == OPEN_END)
        )
    }
    new_rows = []
    received = set()
    for r in rows:
        received.add(r.date)
        cur = existing.get(r.date)
        if cur is None:
            new_rows.append(
                dict(
                    indicator_id=ind.id, date=r.date, value=r.value, realtime_start=today,
                    realtime_end=OPEN_END, value_type=ind.value_type, refresh_run_id=run_id,
                )
            )
            counts["inserted"] += 1
        elif _same(cur.value, r.value):
            counts["unchanged"] += 1
        else:
            counts["revised"] += 1
            if cur.realtime_start >= today:
                cur.value = r.value  # same-day re-run: correct in place
                cur.refresh_run_id = run_id
            else:
                cur.realtime_end = today - dt.timedelta(days=1)
                new_rows.append(
                    dict(
                        indicator_id=ind.id, date=r.date, value=r.value, realtime_start=today,
                        realtime_end=OPEN_END, value_type=ind.value_type, refresh_run_id=run_id,
                    )
                )
    session.flush()
    if new_rows:
        session.execute(insert(Observation), new_rows)
    not_received = set(existing) - received
    if window_start is not None:  # incremental fetch: older dates were not requested
        not_received = {d for d in not_received if d >= window_start}
    counts["retained"] = len(not_received)
    return counts


def store_vintages(
    session: Session, ind: Indicator, rows: list[RawObservation], run_id: int | None
) -> dict[str, int]:
    dates = {r.date for r in rows}
    before = session.query(Observation).filter(Observation.indicator_id == ind.id).count()
    if dates:
        session.execute(
            delete(Observation).where(Observation.indicator_id == ind.id, Observation.date.in_(dates))
        )
    payload = [
        dict(
            indicator_id=ind.id, date=r.date, value=r.value,
            realtime_start=r.realtime_start, realtime_end=r.realtime_end or OPEN_END,
            value_type=ind.value_type, refresh_run_id=run_id,
        )
        for r in rows
    ]
    for i in range(0, len(payload), 20_000):
        session.execute(insert(Observation), payload[i : i + 20_000])
    after = session.query(Observation).filter(Observation.indicator_id == ind.id).count()
    revised = len(rows) - len(dates)  # rows beyond the first vintage of each date
    return {"inserted": max(after - before, 0), "revised": revised, "unchanged": 0, "retained": 0}


def current_series(session: Session, indicator_id: int) -> pd.Series:
    rows = session.execute(
        select(Observation.date, Observation.value)
        .where(Observation.indicator_id == indicator_id, Observation.realtime_end == OPEN_END)
        .order_by(Observation.date)
    ).all()
    if not rows:
        return pd.Series(dtype=float)
    idx = pd.DatetimeIndex([r[0] for r in rows])
    return pd.Series([r[1] for r in rows], index=idx, dtype=float)


def refresh_status(session: Session, ind: Indicator, now: dt.datetime | None = None) -> None:
    status, notes = compute_status(
        catalog_available=ind.catalog_available,
        frequency=ind.frequency,
        last_observation_date=ind.last_observation_date,
        last_successful_update=ind.last_successful_update,
        last_revision_at=ind.last_revision_at,
        last_error=ind.last_error,
        is_model_estimate=ind.value_type == ValueType.estimate,
        now=now,
    )
    ind.quality_status = status
    ind.quality_notes = notes


def _record_findings(session: Session, ind: Indicator, run_id: int, findings) -> None:
    # Previous open findings are superseded by this run's findings (history is kept).
    session.execute(
        update(DataQualityIssue)
        .where(DataQualityIssue.indicator_id == ind.id, DataQualityIssue.resolved.is_(False))
        .values(resolved=True)
    )
    for f in findings:
        session.add(
            DataQualityIssue(
                indicator_id=ind.id, run_id=run_id, check=f.check, severity=f.severity,
                observation_date=f.observation_date, detail=f.detail, context=f.context or None,
            )
        )


def ingest_indicator(
    session: Session,
    ind: Indicator,
    run: RefreshRun,
    connector: Connector,
    *,
    vintages: bool,
    now: dt.datetime,
) -> RefreshLog:
    t0 = time.monotonic()
    defn = load_indicators().get(ind.key)
    entry = RefreshLog(run_id=run.id, indicator_id=ind.id, status="failed")
    ind.last_retrieved_at = now
    try:
        result: FetchResult = connector.fetch(
            ind.source_series_id, vintages=vintages, with_publisher=not ind.publisher,
            have_until=ind.last_observation_date,
        )
        rows = result.observations
        entry.rows_received = len(rows)
        if not rows:
            raise ConnectorError("Source returned no observations")
        findings = []
        deduped = _dedupe(rows, result.is_vintage_history)
        if result.is_vintage_history:
            counts = store_vintages(session, ind, deduped, run.id)
        else:
            counts = store_latest(session, ind, deduped, run.id, now.date(), result.window_start)
        session.flush()

        m = result.metadata
        if defn:
            findings += metadata_mismatch(defn.frequency, defn.units, m.frequency_short, m.units)
        ind.units = m.units or ind.units
        ind.frequency = m.frequency or ind.frequency
        ind.seasonal_adjustment = m.seasonal_adjustment or ind.seasonal_adjustment
        ind.source_last_updated = m.last_updated or ind.source_last_updated
        ind.source_notes = m.notes
        ind.publisher = m.publisher or ind.publisher
        ind.release_name = m.release_name or ind.release_name
        series = current_series(session, ind.id)
        valid = series.dropna()
        ind.first_observation_date = valid.index[0].date() if len(valid) else None
        ind.last_observation_date = valid.index[-1].date() if len(valid) else None
        if counts["revised"] and not result.is_vintage_history:
            ind.last_revision_at = now
        ind.last_successful_update = now
        ind.last_error = None
        findings += run_checks(
            deduped, series, vintage=result.is_vintage_history, frequency=ind.frequency, units=ind.units
        )
        if counts["revised"] and not result.is_vintage_history:
            findings.append(
                Finding("revision", "info", f"Source revised {counts['revised']} previously stored value(s); prior values kept as history.")
            )
        if counts["retained"]:
            findings.append(
                Finding(
                    "retained_history",
                    "info",
                    f"{counts['retained']} stored observation(s) are no longer served by the source "
                    "(e.g. licence-limited history windows). They are retained.",
                )
            )
        _record_findings(session, ind, run.id, findings)
        entry.status = "success"
        entry.rows_inserted = counts["inserted"]
        entry.rows_revised = counts["revised"]
        entry.rows_unchanged = counts["unchanged"]
    except Exception as exc:  # noqa: BLE001 - every failure is logged, never swallowed silently
        session.rollback()
        ind = session.merge(ind)
        msg = redact(f"{type(exc).__name__}: {exc}")  # errors are shown in the UI: strip API keys
        log.warning("Refresh failed for %s: %s", ind.key, msg)
        ind.last_error = msg[:2000]
        ind.last_retrieved_at = now
        session.add(
            DataQualityIssue(indicator_id=ind.id, run_id=run.id, check="source_error", severity="error", detail=msg[:2000])
        )
        entry = RefreshLog(run_id=run.id, indicator_id=ind.id, status="failed", error=msg[:2000])
    refresh_status(session, ind, now)
    entry.duration_ms = int((time.monotonic() - t0) * 1000)
    session.add(entry)
    session.commit()
    return entry


def select_indicators(session: Session, keys: Iterable[str] | None, vintages: bool) -> list[Indicator]:
    q = select(Indicator).where(
        Indicator.catalog_available.is_(True), Indicator.source_series_id.is_not(None),
        Indicator.panel_key.is_(None),  # geographic panels refresh through pipeline/panels.py
    )
    if keys:
        q = q.where(Indicator.key.in_(list(keys)))
    if vintages:
        q = q.where(Indicator.track_vintages.is_(True))
    return list(session.scalars(q.order_by(Indicator.key)))


def run_refresh(
    session: Session,
    *,
    keys: Iterable[str] | None = None,
    vintages: bool = False,
    trigger: str = "cli",
    connector_factory: ConnectorFactory | None = None,
    now: dt.datetime | None = None,
) -> RefreshRun:
    """Refresh the selected indicators. Each indicator is committed independently so a
    failure in one never loses the others."""
    now = now or dt.datetime.now(dt.UTC)
    factory = connector_factory or get_connector
    run = RefreshRun(trigger=trigger, mode="vintages" if vintages else "latest", started_at=now)
    session.add(run)
    session.commit()
    indicators = select_indicators(session, keys, vintages)
    connectors: dict[str, Connector] = {}
    # Let connectors that can batch (BLS: 50 series per query) fetch everything up front.
    by_source: dict[str, list[Indicator]] = {}
    for ind in indicators:
        by_source.setdefault(ind.source.code, []).append(ind)
    for code, inds in by_source.items():
        try:
            conn = factory(code)
        except Exception:  # noqa: BLE001 - reported per indicator below
            continue
        connectors[code] = conn
        if hasattr(conn, "prefetch"):
            try:
                conn.prefetch([(i.source_series_id, i.last_observation_date) for i in inds], vintages=vintages)
            except Exception as exc:  # noqa: BLE001 - each indicator then fails (or retries) on its own
                log.warning("Batch fetch for %s failed: %s", code, redact(str(exc)))
    for ind in indicators:
        code = ind.source.code
        run.indicators_attempted += 1
        try:
            conn = connectors.get(code) or factory(code)
            connectors[code] = conn
        except Exception as exc:  # noqa: BLE001
            ind.last_error = str(exc)
            session.add(RefreshLog(run_id=run.id, indicator_id=ind.id, status="failed", error=str(exc)))
            refresh_status(session, ind, now)
            run.indicators_failed += 1
            session.commit()
            continue
        entry = ingest_indicator(session, ind, run, conn, vintages=vintages, now=now)
        if entry.status == "success":
            run.indicators_succeeded += 1
        else:
            run.indicators_failed += 1
        session.commit()
    run.finished_at = dt.datetime.now(dt.UTC)
    if run.indicators_attempted == 0:
        run.status, run.message = "success", "Nothing to refresh."
    elif run.indicators_failed == 0:
        run.status = "success"
    elif run.indicators_succeeded == 0:
        run.status = "failed"
    else:
        run.status = "partial"
    session.commit()
    log.info(
        "Refresh %s (%s): %d ok, %d failed", run.id, run.mode, run.indicators_succeeded, run.indicators_failed
    )
    return run


def recompute_all_statuses(session: Session, now: dt.datetime | None = None) -> None:
    """Statuses age over time even without new data (current -> delayed -> stale)."""
    for ind in session.scalars(select(Indicator)):
        refresh_status(session, ind, now)
    session.commit()
