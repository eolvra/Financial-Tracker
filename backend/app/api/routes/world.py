"""International purchasing power: every country, World Bank panels (catalog/panels.yaml, level world).

All countries are treated alike: lists are alphabetical and the United States appears only
as the reference point. One figure is *derived* here and labelled as such: the consumer price
level vs the U.S. (PPP factor for household consumption / market exchange rate, same year),
and from it "what $100 buys". Nothing is interpolated: each figure is the latest year the
source has for that country, and the year is always shown.
"""
from __future__ import annotations

from typing import Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.catalog import load_panels
from app.db import get_db
from app.models import OPEN_END, Geography, Indicator, Observation

router = APIRouter(prefix="/world", tags=["world"])

METRICS = ("gdp_pc_ppp", "ppp_gdp", "ppp_private", "fx_avg", "inflation")
DERIVED = "consumer_price_level"
DERIVED_GDP = "price_level"  # whole-economy price level, derived (the World Bank retired PA.NUS.PPPC.RF)
NOTES = [
    "PPP (purchasing power parity) figures come from the International Comparison Program's price surveys (2017 and 2021 rounds) and are estimated between rounds; they are revised when a new round is published.",
    "Price levels compare the same basket at market exchange rates: 0.6 means about 40% cheaper than the U.S. for that basket on average. Cities, rural areas and individual budgets differ.",
    "Consumer price inflation uses each country's own CPI basket, so small differences between countries are not meaningful.",
    "Latest available year differs by country and is shown next to every figure; nothing is filled in.",
]


def _world_panels() -> dict[str, str]:
    """panel key -> metric for the world panels."""
    return {k: p.metric for k, p in load_panels().items() if p.level == "world"}


def _load(db: Session, metrics: set[str] | None = None, codes: set[str] | None = None):
    panels = {k: m for k, m in _world_panels().items() if not metrics or m in metrics}
    q = select(Indicator).where(Indicator.panel_key.in_(list(panels)), Indicator.catalog_available.is_(True))
    if codes:
        q = q.where(Indicator.geography_code.in_(list(codes)))
    inds = {i.id: i for i in db.scalars(q)}
    if not inds:
        return {}, {}
    rows = db.execute(
        select(Observation.indicator_id, Observation.date, Observation.value)
        .where(Observation.indicator_id.in_(list(inds)), Observation.realtime_end == OPEN_END)
        .order_by(Observation.indicator_id, Observation.date)
    ).all()
    df = pd.DataFrame(rows, columns=["id", "date", "value"])
    series: dict[str, dict[str, pd.Series]] = {}  # code -> metric -> series (annual, by year)
    for iid, grp in df.groupby("id"):
        ind = inds[iid]
        s = pd.Series(grp["value"].astype(float).values, index=pd.DatetimeIndex(grp["date"]).year)
        series.setdefault(ind.geography_code, {})[panels[ind.panel_key]] = s
    names = {g.code: g.name for g in db.scalars(select(Geography).where(Geography.code.in_(list(series))))}
    statuses = {}
    for ind in inds.values():
        statuses.setdefault(ind.geography_code, {})[panels[ind.panel_key]] = ind.quality_status.value
    return series, {"names": names, "statuses": statuses}


def _consumer_price_level(m: dict[str, pd.Series], ppp: str = "ppp_private") -> pd.Series:
    """PPP conversion factor / market exchange rate, same year (U.S. = 1)."""
    if ppp not in m or "fx_avg" not in m:
        return pd.Series(dtype=float)
    df = pd.concat([m[ppp], m["fx_avg"]], axis=1, join="inner").dropna()
    df = df[df.iloc[:, 1] > 0]
    return df.iloc[:, 0] / df.iloc[:, 1]


def _latest(s: pd.Series) -> dict[str, Any] | None:
    s = s.dropna()
    if s.empty:
        return None
    return {"value": round(float(s.iloc[-1]), 6), "year": int(s.index[-1])}


@router.get("/table")
def table(db: Session = Depends(get_db)):
    series, info = _load(db)
    if not series:
        return {"rows": [], "notes": NOTES, "note": "Not loaded yet. Run refresh-local (or wait for the daily job)."}
    rows = []
    for code, m in series.items():
        cpl = _consumer_price_level(m)
        latest = {k: _latest(m[k]) if k in m else None for k in METRICS}
        latest[DERIVED] = _latest(cpl)
        latest[DERIVED_GDP] = _latest(_consumer_price_level(m, "ppp_gdp"))
        lc = latest[DERIVED]
        rows.append({
            "code": code, "name": info["names"].get(code, code), "latest": latest,
            "dollar_100_buys": None if not lc or not lc["value"] else {"value": round(100 / lc["value"], 1), "year": lc["year"]},
            "status": (info["statuses"].get(code) or {}).get("gdp_pc_ppp"),
        })
    rows.sort(key=lambda r: (r["code"] != "US", r["name"].lower()))
    return {
        "rows": rows, "notes": NOTES,
        "derived": {
            DERIVED: "Derived by the platform: PPP conversion factor for private consumption divided by the official "
                     "exchange rate, same year (World Bank PA.NUS.PRVT.PP / PA.NUS.FCRF). U.S. = 1.",
            DERIVED_GDP: "Derived by the platform: PPP conversion factor for GDP divided by the official exchange rate, "
                         "same year (PA.NUS.PPP / PA.NUS.FCRF). U.S. = 1.",
            "dollar_100_buys": "Derived: 100 / consumer price level. What $100, exchanged at the market rate, buys there, "
                               "in U.S. prices. An average for the household basket, not a quote.",
        },
    }


@router.get("/series")
def world_series(metric: str = Query(..., pattern=f"^({'|'.join(METRICS + (DERIVED, DERIVED_GDP))})$"),
                 codes: str = Query(..., description="Comma-separated country codes (US, MEX, ...)"),
                 db: Session = Depends(get_db)):
    want = {c.strip() for c in codes.split(",") if c.strip()} | {"US"}
    if len(want) > 9:
        raise HTTPException(400, "Up to 8 countries plus the U.S.")
    derived = metric in (DERIVED, DERIVED_GDP)
    need = {"ppp_private" if metric == DERIVED else "ppp_gdp", "fx_avg"} if derived else {metric}
    series, info = _load(db, need, want)
    panels = load_panels()
    meta = next((p for p in panels.values() if p.level == "world" and p.metric == metric), None)
    out = []
    for code in sorted(want, key=lambda c: (c != "US", info.get("names", {}).get(c, c))):
        m = series.get(code, {})
        s = (_consumer_price_level(m, "ppp_private" if metric == DERIVED else "ppp_gdp") if derived
             else m.get(metric, pd.Series(dtype=float)))
        s = s.dropna()
        out.append({"code": code, "name": info.get("names", {}).get(code, code),
                    "points": [[f"{int(y)}-01-01", round(float(v), 6)] for y, v in s.items()]})
    return {
        "metric": metric,
        "label": {DERIVED: "Consumer price level vs the U.S. (derived)", DERIVED_GDP: "Price level vs the U.S., whole economy (derived)"}.get(metric) or (meta.name if meta else metric),
        "units": "Ratio to U.S. prices (U.S. = 1)" if derived else (meta.units if meta else ""),
        "description": None if derived else (meta.description if meta else None),
        "limitations": None if derived else (meta.limitations if meta else None),
        "derived": derived, "series": out,
    }
