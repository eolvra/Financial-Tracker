"""Reference periods for cycle comparisons.

Two kinds of periods are kept separate on purpose:

* ``recession`` - official U.S. business-cycle contractions dated by the NBER Business
  Cycle Dating Committee (peak month to trough month). Source:
  https://www.nber.org/research/data/us-business-cycle-expansions-and-contractions
* ``market``    - stock-market drawdowns (S&P 500 closing high to closing low). These are
  market episodes, not recessions.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import pandas as pd

from app.analytics.transforms import is_rate_like


@dataclass(frozen=True)
class Period:
    id: str
    label: str
    kind: str  # recession | market
    start: str  # ISO date
    end: str
    source: str


NBER = "NBER Business Cycle Dating Committee"
SP = "S&P 500 closing prices (peak to trough)"

PERIODS: list[Period] = [
    Period("rec_1969", "1969-70 recession", "recession", "1969-12-01", "1970-11-01", NBER),
    Period("rec_1973", "1973-75 recession", "recession", "1973-11-01", "1975-03-01", NBER),
    Period("rec_1980", "1980 recession", "recession", "1980-01-01", "1980-07-01", NBER),
    Period("rec_1981", "1981-82 recession", "recession", "1981-07-01", "1982-11-01", NBER),
    Period("rec_1990", "1990-91 recession", "recession", "1990-07-01", "1991-03-01", NBER),
    Period("rec_2001", "2001 recession", "recession", "2001-03-01", "2001-11-01", NBER),
    Period("rec_2007", "2007-09 recession (Great Recession)", "recession", "2007-12-01", "2009-06-01", NBER),
    Period("rec_2020", "2020 recession (COVID-19)", "recession", "2020-02-01", "2020-04-01", NBER),
    Period("mkt_2000", "2000-02 dot-com bear market", "market", "2000-03-24", "2002-10-09", SP),
    Period("mkt_2007", "2007-09 financial-crisis bear market", "market", "2007-10-09", "2009-03-09", SP),
    Period("mkt_2020", "2020 COVID-19 crash", "market", "2020-02-19", "2020-03-23", SP),
    Period("mkt_2022", "2022 inflation and rate-hike bear market", "market", "2022-01-03", "2022-10-12", SP),
]
PERIODS_BY_ID = {p.id: p for p in PERIODS}


def list_periods() -> list[dict]:
    return [asdict(p) for p in PERIODS]


def recession_periods() -> list[dict]:
    return [asdict(p) for p in PERIODS if p.kind == "recession"]


def compare_cycles(
    s: pd.Series,
    period_ids: list[str],
    *,
    units: str | None,
    months_before: int = 12,
    months_after: int = 36,
) -> dict:
    """Align a series around the start of each period.

    Rates/percent series are shown as the change in percentage points from the period
    start; other series are rebased so the period-start value = 100. The current cycle is
    added as "Latest" aligned so that its most recent observation is month 0 - this lets
    the user see the path *into* past episodes alongside today, without implying that a
    new episode has begun.
    """
    x = s.dropna()
    rate_like = is_rate_like(units)
    out = {"basis": "change in percentage points from start" if rate_like else "index, start of period = 100", "series": []}
    if x.empty:
        return out
    monthly = x.resample("MS").last().dropna()

    def align(anchor: pd.Timestamp, label: str, pid: str, kind: str) -> dict | None:
        lo = anchor - pd.DateOffset(months=months_before)
        hi = anchor + pd.DateOffset(months=months_after)
        w = monthly[(monthly.index >= lo) & (monthly.index <= hi)]
        anchor_m = anchor.to_period("M").to_timestamp()
        if anchor_m not in monthly.index or w.empty:
            return None
        base = monthly[anchor_m]
        if not rate_like and base <= 0:
            return None
        vals = w - base if rate_like else w / base * 100
        months = [(d.year - anchor_m.year) * 12 + (d.month - anchor_m.month) for d in w.index]
        return {"id": pid, "label": label, "kind": kind, "anchor": anchor_m.date().isoformat(),
                "points": [[m, float(v)] for m, v in zip(months, vals.values, strict=True)]}

    for pid in period_ids:
        p = PERIODS_BY_ID.get(pid)
        if not p:
            continue
        res = align(pd.Timestamp(p.start), p.label, p.id, p.kind)
        if res:
            out["series"].append(res)
        else:
            out.setdefault("unavailable", []).append({"id": p.id, "label": p.label, "reason": "No data for this period"})
    latest_anchor = monthly.index[-1]
    res = align(latest_anchor, f"Latest (month 0 = {latest_anchor.strftime('%b %Y')})", "latest", "current")
    if res:
        out["series"].append(res)
    return out
