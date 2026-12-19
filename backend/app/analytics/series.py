"""Loading observations as pandas Series, optionally as known at a past date (vintage)."""
from __future__ import annotations

import datetime as dt

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import OPEN_END, Observation


def load_series(
    session: Session,
    indicator_id: int,
    *,
    start: dt.date | None = None,
    end: dt.date | None = None,
    as_of: dt.date | None = None,
) -> pd.Series:
    """Return the indicator as a float Series indexed by date.

    ``as_of`` returns the values that were published and current on that date (requires
    vintage history; without it, only revisions the platform itself observed are known).
    Missing values stay NaN - nothing is filled or interpolated.
    """
    q = select(Observation.date, Observation.value).where(Observation.indicator_id == indicator_id)
    if as_of is None:
        q = q.where(Observation.realtime_end == OPEN_END)
    else:
        q = q.where(Observation.realtime_start <= as_of, Observation.realtime_end >= as_of)
    if start:
        q = q.where(Observation.date >= start)
    if end:
        q = q.where(Observation.date <= end)
    rows = session.execute(q.order_by(Observation.date)).all()
    if not rows:
        return pd.Series(dtype=float, name="value")
    return pd.Series(
        [r[1] for r in rows], index=pd.DatetimeIndex([r[0] for r in rows], name="date"), dtype=float, name="value"
    )


def revision_history(session: Session, indicator_id: int, date: dt.date) -> list[dict]:
    rows = session.scalars(
        select(Observation)
        .where(Observation.indicator_id == indicator_id, Observation.date == date)
        .order_by(Observation.realtime_start)
    ).all()
    return [
        {
            "value": r.value,
            "realtime_start": r.realtime_start.isoformat(),
            "realtime_end": None if r.realtime_end == OPEN_END else r.realtime_end.isoformat(),
        }
        for r in rows
    ]
