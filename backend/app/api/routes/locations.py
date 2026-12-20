"""Local housing: states and metro areas (geographic panels, see catalog/panels.yaml).

Every number comes from a stored panel indicator. Ratios (price-to-income, rent-to-income)
are *derived* here from two published series for the same place and year, and are
labelled as such; nothing is interpolated or estimated.
"""
from __future__ import annotations

import datetime as dt
import time
from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.service import full_series
from app.catalog import load_panels
from app.db import get_db
from app.models import OPEN_END, Geography, Indicator, Observation

router = APIRouter(prefix="/locations", tags=["locations"])

METRICS = {
    # metric: (label, comparison panel for the U.S. by place level)
    "hpi": ("House price index (FHFA purchase-only, SA)", {"state": "hpi_us_q"}),
    "hpi_at": ("House price index (FHFA all-transactions)", {"metro": "hpi_us_at", "metro_division": "hpi_us_at"}),
    "home_value": ("Median home value (ACS)", "_us"),
    "rent": ("Median gross rent (ACS)", "_us"),
    "income": ("Median household income (ACS)", "_us"),
}
LEVEL_PANEL_SUFFIX = {"state": "state", "metro": "metro", "metro_division": "metro", "country": "us"}


def _f(x) -> float | None:
    return None if x is None or pd.isna(x) else round(float(x), 6)


def _pct_change(s: pd.Series, years: int) -> tuple[float | None, str | None]:
    s = s.dropna()
    if len(s) < 2:
        return None, None
    last_d = s.index[-1]
    target = last_d - pd.DateOffset(years=years)
    prior = s[s.index <= target]
    if prior.empty or prior.index[-1] < target - pd.DateOffset(days=31):
        return None, None  # no observation close enough: no estimate
    v0 = prior.iloc[-1]
    return (_f((s.iloc[-1] / v0 - 1) * 100) if v0 else None), prior.index[-1].date().isoformat()


def _points(s: pd.Series) -> list[list]:
    return [[d.date().isoformat(), _f(v)] for d, v in s.items()]


def _panel_for(metric: str, level: str) -> str | None:
    p = load_panels()
    for k, d in p.items():
        if d.metric == metric and d.level == LEVEL_PANEL_SUFFIX.get(level):
            return k
    return None


def _us_panel(metric: str, level: str) -> str | None:
    _, cmp_ = METRICS[metric]
    if cmp_ == "_us":
        return _panel_for(metric, "country")
    return cmp_.get(level)


def _metric_block(db: Session, ind: Indicator | None, us: Indicator | None) -> dict[str, Any] | None:
    if ind is None:
        return None
    s = full_series(db, ind).dropna()
    us_s = full_series(db, us).dropna() if us is not None else pd.Series(dtype=float)
    ch1, _ = _pct_change(s, 1)
    ch5, _ = _pct_change(s, 5)
    us1, _ = _pct_change(us_s, 1) if len(us_s) else (None, None)
    us5, _ = _pct_change(us_s, 5) if len(us_s) else (None, None)
    return {
        "key": ind.key, "name": ind.name, "units": ind.units, "units_short": ind.units_short,
        "frequency": ind.frequency, "status": ind.quality_status.value, "source": ind.source.organization if ind.source else None,
        "description": ind.description, "limitations": ind.limitations, "notes": ind.source_notes,
        "latest": _f(s.iloc[-1]) if len(s) else None, "latest_date": s.index[-1].date().isoformat() if len(s) else None,
        "change_1y_pct": ch1, "change_5y_pct": ch5,
        "us": None if us is None else {
            "key": us.key, "latest": _f(us_s.iloc[-1]) if len(us_s) else None,
            "latest_date": us_s.index[-1].date().isoformat() if len(us_s) else None,
            "change_1y_pct": us1, "change_5y_pct": us5, "points": _points(us_s),
        },
        "points": _points(s),
    }


def _ratio(num: pd.Series, den: pd.Series, factor: float = 1.0) -> pd.Series:
    df = pd.concat([num, den], axis=1, join="inner").dropna()
    if df.empty:
        return pd.Series(dtype=float)
    return df.iloc[:, 0] * factor / df.iloc[:, 1]


@router.get("")
def list_locations(level: str | None = Query(None, pattern="^(state|metro)$"), q: str | None = None,
                   db: Session = Depends(get_db)):
    rows = db.execute(
        select(Geography.code, Geography.name, Geography.level, Indicator.panel_key, Geography.parent_code)
        .join(Indicator, Indicator.geography_code == Geography.code)
        .where(Indicator.panel_key.is_not(None), Indicator.last_observation_date.is_not(None),
               Indicator.catalog_available.is_(True))
    ).all()
    panels = load_panels()
    out: dict[str, dict] = {}
    for code, name, lvl, pk, parent in rows:
        if code == "US":
            continue
        if level == "state" and lvl != "state":
            continue
        if level == "metro" and lvl not in ("metro", "metro_division"):
            continue
        if q and q.lower() not in name.lower() and q.lower() not in code.lower():
            continue
        e = out.setdefault(code, {"code": code, "name": name, "level": lvl, "metrics": [],
                                  "parent": parent if lvl == "metro_division" and parent != "US" else None})
        m = panels[pk].metric if pk in panels else None
        if m and m not in e["metrics"]:
            e["metrics"].append(m)
    # Metropolitan divisions are listed right after their metro area (FHFA publishes home
    # prices for the largest metros only by division, the Census publishes both).
    for e in out.values():
        e["parent_name"] = out[e["parent"]]["name"] if e.get("parent") in out else None
        e["divisions"] = sorted(d["code"] for d in out.values() if d.get("parent") == e["code"])

    def sort_key(e):
        if e.get("parent") in out:
            return (e["level"] == "state", out[e["parent"]]["name"].lower(), 1, e["name"].lower())
        return (e["level"] == "state", e["name"].lower(), 0, "")
    return sorted(out.values(), key=sort_key)


@router.get("/rankings")
def rankings(metric: str = Query("hpi", pattern="^(hpi|hpi_at|home_value|rent|income)$"),
             level: str = Query("state", pattern="^(state|metro)$"), db: Session = Depends(get_db)):
    panel = _panel_for(metric, level)
    if not panel:
        raise HTTPException(404, f"No {metric} data at {level} level")
    t0 = time.monotonic()
    inds = {i.id: i for i in db.scalars(select(Indicator).where(Indicator.panel_key == panel, Indicator.catalog_available.is_(True)))}
    if not inds:
        return {"metric": metric, "level": level, "panel": panel, "rows": [], "note": "Not loaded yet. Run refresh-local."}
    obs = db.execute(
        select(Observation.indicator_id, Observation.date, Observation.value)
        .where(Observation.indicator_id.in_(list(inds)), Observation.realtime_end == OPEN_END)
        .order_by(Observation.indicator_id, Observation.date)
    ).all()
    df = pd.DataFrame(obs, columns=["id", "date", "value"])
    geos = {g.code: g for g in db.scalars(select(Geography).where(Geography.code.in_([i.geography_code for i in inds.values()])))}
    rows = []
    for iid, grp in df.groupby("id"):
        s = pd.Series(grp["value"].values, index=pd.DatetimeIndex(grp["date"])).dropna()
        if s.empty:
            continue
        ind = inds[iid]
        g = geos.get(ind.geography_code)
        ch1, _ = _pct_change(s, 1)
        ch5, _ = _pct_change(s, 5)
        rows.append({"code": ind.geography_code, "name": g.name if g else ind.geography_code,
                     "level": g.level if g else level, "latest": _f(s.iloc[-1]),
                     "latest_date": s.index[-1].date().isoformat(), "change_1y_pct": ch1, "change_5y_pct": ch5,
                     "status": ind.quality_status.value})
    rows.sort(key=lambda r: (r["change_1y_pct"] is None, -(r["change_1y_pct"] or 0)))
    us_key = _us_panel(metric, level)
    us = db.scalar(select(Indicator).where(Indicator.key == f"{us_key}:US")) if us_key else None
    us_block = None
    if us is not None:
        us_s = full_series(db, us).dropna()
        if len(us_s):
            us_block = {"latest": _f(us_s.iloc[-1]), "latest_date": us_s.index[-1].date().isoformat(),
                        "change_1y_pct": _pct_change(us_s, 1)[0], "change_5y_pct": _pct_change(us_s, 5)[0]}
    label, _ = METRICS[metric]
    return {"metric": metric, "label": label, "level": level, "panel": panel, "us": us_block, "rows": rows,
            "basis": "Ranked by the change over the latest 12 months available for each place. Index levels are not "
                     "comparable across places; changes are.",
            "elapsed_ms": int((time.monotonic() - t0) * 1000)}


@router.get("/{code}")
def location(code: str, db: Session = Depends(get_db)):
    g = db.scalar(select(Geography).where(Geography.code == code))
    if g is None or code == "US":
        raise HTTPException(404, f"Unknown location '{code}'")
    inds = {i.panel_key: i for i in db.scalars(
        select(Indicator).options(joinedload(Indicator.source)).where(Indicator.geography_code == code, Indicator.panel_key.is_not(None), Indicator.catalog_available.is_(True)))}
    panels = load_panels()
    metrics: dict[str, Any] = {}
    series: dict[str, pd.Series] = {}
    us_series: dict[str, pd.Series] = {}
    for pk, ind in inds.items():
        p = panels.get(pk)
        if p is None:
            continue
        us_key = _us_panel(p.metric, g.level)
        us = db.scalar(select(Indicator).options(joinedload(Indicator.source)).where(Indicator.key == f"{us_key}:US")) if us_key else None
        metrics[p.metric] = _metric_block(db, ind, us) | {"label": METRICS[p.metric][0]}
        series[p.metric] = full_series(db, ind).dropna()
        if us is not None:
            us_series[p.metric] = full_series(db, us).dropna()
    derived = {}
    for name, (num, den, factor, label, unit) in {
        "price_to_income": ("home_value", "income", 1.0, "Median home value / median household income", "ratio"),
        "rent_to_income": ("rent", "income", 1200.0, "Median gross rent x 12 / median household income", "percent"),
    }.items():
        if num in series and den in series:
            r = _ratio(series[num], series[den], factor)
            ru = _ratio(us_series.get(num, pd.Series(dtype=float)), us_series.get(den, pd.Series(dtype=float)), factor) \
                if num in us_series and den in us_series else pd.Series(dtype=float)
            if len(r):
                derived[name] = {
                    "label": label, "units": unit, "derived": True,
                    "note": "Derived by the platform from two ACS estimates for the same place and year. Both are "
                            "survey estimates with margins of error, so small differences are not meaningful.",
                    "latest": _f(r.iloc[-1]), "latest_date": r.index[-1].date().isoformat(),
                    "us_latest": _f(ru.iloc[-1]) if len(ru) else None, "points": _points(r), "us_points": _points(ru),
                }
    parent = None
    if g.level == "metro_division" and g.parent_code and g.parent_code != "US":
        pg = db.scalar(select(Geography).where(Geography.code == g.parent_code))
        parent = {"code": pg.code, "name": pg.name} if pg else None
    divisions = [{"code": d.code, "name": d.name} for d in db.scalars(
        select(Geography).where(
            Geography.parent_code == g.code, Geography.level == "metro_division",
            Geography.code.in_(select(Indicator.geography_code).where(Indicator.catalog_available.is_(True),
                                                                       Indicator.panel_key.is_not(None))),
        ).order_by(Geography.name))]
    return {"code": g.code, "name": g.name, "level": g.level, "metrics": metrics, "derived": derived,
            "parent": parent, "divisions": divisions,
            "notes": [
                "Home price indexes measure price changes for the same homes over time; their levels are not comparable between places.",
                "ACS values are survey estimates in nominal dollars of each year; 2020 is missing because the Census Bureau did not release standard 1-year estimates for it.",
            ]}
