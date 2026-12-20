import datetime as dt
import io

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.analytics.series import load_series, revision_history
from app.analytics.transforms import TRANSFORMS, apply_transform
from app.api.service import full_series, get_indicator, indicator_card, indicator_meta, indicators_by_key, points
from app.db import get_db
from app.models import Indicator

router = APIRouter(tags=["indicators"])


@router.get("/indicators")
def list_indicators(
    dashboard: str | None = None, category: str | None = None, available: bool | None = None,
    local: bool = False, db: Session = Depends(get_db),
):
    q = select(Indicator).options(joinedload(Indicator.source)).order_by(Indicator.key)
    q = q.where(Indicator.panel_key.is_not(None) if local else Indicator.panel_key.is_(None))
    if category:
        q = q.where(Indicator.category == category)
    if available is not None:
        q = q.where(Indicator.catalog_available.is_(available))
    rows = db.scalars(q).all()
    if dashboard:
        rows = [r for r in rows if dashboard in (r.dashboards or [])]
    return [indicator_meta(r) for r in rows]


@router.get("/indicators/{key}")
def get_one(key: str, db: Session = Depends(get_db)):
    return indicator_card(db, get_indicator(db, key), spark_years=5)


def _window(s: pd.Series, start: dt.date | None, end: dt.date | None) -> pd.Series:
    if start:
        s = s[s.index >= pd.Timestamp(start)]
    if end:
        s = s[s.index <= pd.Timestamp(end)]
    return s


def _transformed(db: Session, ind: Indicator, transform: str, start, end, as_of) -> pd.Series:
    if transform not in TRANSFORMS:
        raise HTTPException(400, f"Unknown transform '{transform}'")
    freq = indicator_meta(ind)["frequency_code"]
    s = load_series(db, ind.id, as_of=as_of) if as_of else full_series(db, ind)
    if transform in ("index_100", "cumulative_pct"):
        return apply_transform(_window(s, start, end), transform, freq)
    # Compute on full history so the first points of the window have their prior values.
    return _window(apply_transform(s, transform, freq), start, end)


@router.get("/indicators/{key}/observations")
def observations(
    key: str,
    start: dt.date | None = None,
    end: dt.date | None = None,
    transform: str = "level",
    as_of: dt.date | None = Query(None, description="Return values as published on this date (vintage)"),
    format: str = Query("json", pattern="^(json|csv)$"),
    db: Session = Depends(get_db),
):
    ind = get_indicator(db, key)
    s = _transformed(db, ind, transform, start, end, as_of)
    value_type = ind.value_type.value if transform == "level" else "derived"
    if format == "csv":
        buf = io.StringIO()
        buf.write(f"# {ind.name}\n# Source: {ind.source.organization} via {ind.source.name}; series {ind.source_series_id}\n")
        buf.write(f"# Units: {ind.units}; Frequency: {ind.frequency}; Seasonal adjustment: {ind.seasonal_adjustment}\n")
        buf.write(f"# Transform: {TRANSFORMS[transform]}; value type: {value_type}; as of: {as_of or 'latest'}\n")
        buf.write(f"# Retrieved: {ind.last_successful_update}; source URL: {ind.source_url}\n")
        buf.write("date,value\n")
        for d, v in s.items():
            buf.write(f"{d.date().isoformat()},{'' if pd.isna(v) else repr(float(v))}\n")
        buf.seek(0)
        return StreamingResponse(
            iter([buf.getvalue()]), media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{key}_{transform}.csv"'},
        )
    return {
        "indicator": indicator_meta(ind),
        "transform": transform,
        "transform_label": TRANSFORMS[transform],
        "value_type": value_type,
        "as_of": as_of.isoformat() if as_of else None,
        "points": points(s),
    }


@router.get("/series")
def multi_series(
    keys: str,
    start: dt.date | None = None,
    end: dt.date | None = None,
    transform: str = "level",
    db: Session = Depends(get_db),
):
    wanted = [k for k in keys.split(",") if k][:12]
    found = indicators_by_key(db, wanted)
    missing = [k for k in wanted if k not in found]
    if missing:
        raise HTTPException(404, f"Unknown indicator(s): {', '.join(missing)}")
    if transform in ("index_100", "cumulative_pct"):
        # Rebase every series at the same date: the first date on which all have data.
        firsts = []
        for k in wanted:
            v = _window(full_series(db, found[k]), start, end).dropna()
            if len(v):
                firsts.append(v.index[0].date())
        if firsts:
            start = max(firsts)
    out = []
    for k in wanted:
        ind = found[k]
        s = _transformed(db, ind, transform, start, end, None)
        out.append({"indicator": indicator_meta(ind), "points": points(s),
                    "value_type": ind.value_type.value if transform == "level" else "derived"})
    return {"transform": transform, "transform_label": TRANSFORMS.get(transform), "series": out}


@router.get("/indicators/{key}/revisions")
def revisions(key: str, date: dt.date, db: Session = Depends(get_db)):
    ind = get_indicator(db, key)
    return {"key": key, "date": date.isoformat(), "vintages": revision_history(db, ind.id, date)}
