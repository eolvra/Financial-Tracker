"""Series specs for sources without a single series ID.

A spec is ``<path>?key=value&key=value`` (query-string style), e.g.
``v2/accounting/od/debt_to_penny?date=record_date&value=tot_pub_debt_out_amt&scale=1e-9``.
Values may contain spaces, colons and commas; ``&`` and ``=`` separate keys.
"""
from __future__ import annotations

import datetime as dt
from urllib.parse import parse_qsl

from app.connectors.base import ConnectorError, RawObservation


def parse_spec(spec: str) -> tuple[str, dict[str, str]]:
    if "?" not in spec and "=" in spec:  # query only, no path (FHFA)
        return "", dict(parse_qsl(spec, keep_blank_values=True))
    path, _, query = spec.partition("?")
    return path.strip(), dict(parse_qsl(query, keep_blank_values=True))


def month_start(d: dt.date) -> dt.date:
    return d.replace(day=1)


def quarter_start(d: dt.date) -> dt.date:
    return dt.date(d.year, 3 * ((d.month - 1) // 3) + 1, 1)


def to_period(rows: list[RawObservation], period: str | None, agg: str = "last") -> list[RawObservation]:
    """Map dates to the start of their month/quarter (the platform's convention for monthly
    and quarterly data). Several values in one period are reduced explicitly (``agg``), never
    silently: ``last`` keeps the latest-dated value, ``mean`` averages, ``error`` refuses."""
    if not period:
        return rows
    fn = {"m": month_start, "q": quarter_start}.get(period)
    if fn is None:
        raise ConnectorError(f"Unknown period '{period}' in series spec")
    groups: dict[dt.date, list[RawObservation]] = {}
    for r in sorted(rows, key=lambda r: r.date):
        groups.setdefault(fn(r.date), []).append(r)
    out = []
    for d, rs in groups.items():
        if len(rs) > 1 and agg == "error":
            raise ConnectorError(f"{len(rs)} values for period starting {d}; the spec does not say how to combine them")
        vals = [r.value for r in rs if r.value is not None]
        if agg == "mean" and vals:
            v = sum(vals) / len(vals)
        else:
            v = rs[-1].value
        out.append(RawObservation(d, v))
    return out
