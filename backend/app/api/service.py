"""Shared helpers for API routes: serialization and cached series loading."""
from __future__ import annotations

import datetime as dt
import math
import threading
from typing import Any

import pandas as pd
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.analytics.series import load_series
from app.analytics.stats import downsample_for_sparkline, summarize
from app.catalog import load_indicators
from app.models import Indicator
from app.pipeline.status import freq_code

_cache: dict[tuple, pd.Series] = {}
_lock = threading.Lock()
_MAX_CACHE = 3000
_summary_cache: dict[tuple, dict] = {}


def get_indicator(db: Session, key: str) -> Indicator:
    ind = db.scalar(select(Indicator).options(joinedload(Indicator.source)).where(Indicator.key == key))
    if ind is None:
        raise HTTPException(404, f"Unknown indicator '{key}'")
    return ind


def indicators_by_key(db: Session, keys: list[str]) -> dict[str, Indicator]:
    rows = db.scalars(select(Indicator).options(joinedload(Indicator.source)).where(Indicator.key.in_(keys))).all()
    return {r.key: r for r in rows}


def full_series(db: Session, ind: Indicator) -> pd.Series:
    """Current-vintage series, cached until the indicator's next successful update."""
    ck = (ind.id, ind.last_successful_update)
    with _lock:
        if ck in _cache:
            return _cache[ck]
    s = load_series(db, ind.id)
    with _lock:
        if len(_cache) > _MAX_CACHE:
            _cache.clear()
        _cache[ck] = s
    return s


def series_for_key(db: Session, key: str) -> pd.Series:
    ind = db.scalar(select(Indicator).where(Indicator.key == key))
    if ind is None:
        return pd.Series(dtype=float)
    return full_series(db, ind)


def fcode(ind: Indicator) -> str:
    d = load_indicators().get(ind.key)
    return freq_code(ind.frequency) or (d.frequency if d else "m")


def _iso(v: dt.date | dt.datetime | None) -> str | None:
    return v.isoformat() if v else None


def indicator_meta(ind: Indicator) -> dict[str, Any]:
    d = load_indicators().get(ind.key)
    return {
        "key": ind.key,
        "name": ind.name,
        "source": {
            "code": ind.source.code,
            "name": ind.source.name,
            "organization": ind.source.organization,
        },
        "publisher": ind.publisher,
        "release_name": ind.release_name,
        "series_id": ind.source_series_id,
        "source_url": ind.source_url,
        "geography": ind.geography_code,
        "dashboards": ind.dashboards,
        "category": ind.category,
        "units": ind.units,
        "units_short": ind.units_short,
        "frequency": ind.frequency,
        "frequency_code": fcode(ind),
        "seasonal_adjustment": ind.seasonal_adjustment,
        "value_type": ind.value_type.value,
        "listing": d.listing if d else "official",
        "better": d.better if d else "none",
        "fx_quote": d.fx_quote if d else None,
        "percentile_basis": d.basis if d else "level",
        "description": ind.description,
        "why_it_matters": ind.why_it_matters,
        "limitations": ind.limitations,
        "available": ind.catalog_available,
        "unavailable_reason": ind.unavailable_reason,
        "track_vintages": ind.track_vintages,
        "status": ind.quality_status.value,
        "status_notes": ind.quality_notes,
        "first_observation_date": _iso(ind.first_observation_date),
        "last_observation_date": _iso(ind.last_observation_date),
        "source_last_updated": _iso(ind.source_last_updated),
        "last_retrieved_at": _iso(ind.last_retrieved_at),
        "last_successful_update": _iso(ind.last_successful_update),
        "last_revision_at": _iso(ind.last_revision_at),
        "last_error": ind.last_error,
    }


def indicator_card(db: Session, ind: Indicator, spark_years: int = 5) -> dict[str, Any]:
    meta = indicator_meta(ind)
    if not ind.catalog_available or ind.last_observation_date is None:
        return {**meta, "summary": {"available": False}, "sparkline": []}
    s = full_series(db, ind)
    d = load_indicators().get(ind.key)
    basis = d.basis if d else "level"
    sk = (ind.id, ind.last_successful_update, basis)
    summary = _summary_cache.get(sk)
    if summary is None:
        summary = summarize(s, meta["frequency_code"], ind.units, basis=basis)
        if len(_summary_cache) > _MAX_CACHE:
            _summary_cache.clear()
        _summary_cache[sk] = summary
    recent = s[s.index >= (s.index.max() - pd.DateOffset(years=spark_years))] if len(s) else s
    return {**meta, "summary": summary, "sparkline": downsample_for_sparkline(recent)}


def points(s: pd.Series) -> list[list]:
    return [[d.date().isoformat(), None if (v is None or (isinstance(v, float) and math.isnan(v))) else float(v)] for d, v in s.items()]


def callouts_for(db: Session, cards: list[dict[str, Any]], inds: dict[str, Indicator], limit: int) -> list[dict[str, Any]]:
    from app.analytics.callouts import card_callouts, rank, summarize_issues

    found: list[dict[str, Any]] = []
    for c in cards:
        ind = inds.get(c["key"])
        series = full_series(db, ind) if ind is not None and c.get("summary", {}).get("available") else None
        found.extend(card_callouts(c, series))
    ranked = rank([f for f in found if f["kind"] != "data"], limit)
    issue = summarize_issues(cards)
    return ranked + ([issue] if issue else [])
