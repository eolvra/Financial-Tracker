"""Validation checks run on every ingest. Findings are stored as DataQualityIssue rows.

Checks never change data: they only flag it.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from app.analytics.transforms import is_rate_like
from app.connectors.base import RawObservation
from app.pipeline.status import freq_code

POSITIVE_UNIT_HINTS = ("index", "dollars", "number", "thousands", "millions", "billions", "level", "persons", "units")
OUTLIER_Z = 8.0          # robust z-score threshold on period-to-period changes
RECENT_WINDOW = 5        # only the latest N changes are checked for outliers each run


@dataclass
class Finding:
    check: str
    severity: str  # info | warning | error
    detail: str
    observation_date: dt.date | None = None
    context: dict = field(default_factory=dict)


def find_duplicates(rows: list[RawObservation], vintage: bool) -> list[Finding]:
    seen: dict[tuple, int] = {}
    for r in rows:
        k = (r.date, r.realtime_start) if vintage else (r.date,)
        seen[k] = seen.get(k, 0) + 1
    dups = [k for k, n in seen.items() if n > 1]
    if not dups:
        return []
    return [
        Finding(
            "duplicate",
            "error",
            f"Source returned {len(dups)} duplicated observation key(s); only the last value of each was stored.",
            observation_date=dups[0][0],
            context={"examples": [str(k[0]) for k in dups[:10]]},
        )
    ]


def find_missing_values(s: pd.Series) -> list[Finding]:
    missing = s[s.isna()]
    if missing.empty:
        return []
    return [
        Finding(
            "missing_value",
            "info",
            f"{len(missing)} date(s) reported by the source with no value (e.g. market holidays). "
            "They are stored as gaps and never interpolated.",
            observation_date=missing.index[-1].date(),
            context={"latest_missing": [d.date().isoformat() for d in missing.index[-5:]]},
        )
    ]


def _expected_index(start: pd.Timestamp, end: pd.Timestamp, code: str) -> pd.DatetimeIndex | None:
    if code == "m":
        return pd.date_range(start, end, freq="MS")
    if code == "q":
        return pd.date_range(start, end, freq="QS")
    if code == "a":
        return pd.date_range(start, end, freq="YS")
    if code == "w":
        return pd.date_range(start, end, freq=pd.DateOffset(weeks=1))
    return None  # daily series follow business/market calendars; not checked


def find_gaps(s: pd.Series, frequency: str | None) -> list[Finding]:
    code = freq_code(frequency)
    if code in (None, "d") or len(s) < 3:
        return []
    expected = _expected_index(s.index[0], s.index[-1], code)
    if expected is None:
        return []
    # Only meaningful when observation dates align with the period starts.
    if code in ("m", "q", "a") and not s.index.isin(expected).all():
        return []
    missing = expected.difference(s.index)
    if missing.empty:
        return []
    return [
        Finding(
            "gap",
            "warning",
            f"{len(missing)} expected {frequency} period(s) have no observation at all.",
            observation_date=missing[-1].date(),
            context={"missing_periods": [d.date().isoformat() for d in missing[-10:]]},
        )
    ]


def find_outliers(s: pd.Series, units: str | None = None) -> list[Finding]:
    """Flag unusually large recent changes using a robust (median/MAD) z-score.

    Positive level series (prices, indexes, amounts) are judged on percent changes, and the
    reference is the last 10 years, so that a series that has grown many times over (an index
    since 1913, say) is not flagged for ordinary moves at today's scale. Rates and spreads use
    plain differences.
    """
    x = s.dropna()
    if len(x) < 30:
        return []
    pct = not is_rate_like(units) and bool((x > 0).all())
    changes = (x.pct_change() * 100 if pct else x.diff()).dropna()
    ref = changes[changes.index > changes.index[-1] - pd.DateOffset(years=10)]
    if len(ref) < 30:
        ref = changes
    med = ref.median()
    mad = (ref - med).abs().median()
    if mad == 0 or np.isnan(mad):
        return []
    z = 0.6745 * (changes - med) / mad
    recent = z.iloc[-RECENT_WINDOW:]
    out = []
    for ts, zval in recent[recent.abs() > OUTLIER_Z].items():
        out.append(
            Finding(
                "outlier",
                "warning",
                f"Change on {ts.date()} ({changes[ts]:+.4g}{'%' if pct else ''}) is unusually large compared with this "
                f"series' last 10 years (robust z = {zval:.1f}). Flag only; value is kept as published.",
                observation_date=ts.date(),
                context={"change": float(changes[ts]), "robust_z": float(zval)},
            )
        )
    return out


def find_unexpected_values(s: pd.Series, units: str | None) -> list[Finding]:
    if not units or not any(h in units.lower() for h in POSITIVE_UNIT_HINTS):
        return []
    if "percent" in units.lower() or "change" in units.lower():
        return []
    bad = s[s <= 0]
    if bad.empty:
        return []
    return [
        Finding(
            "unexpected_value",
            "info",
            f"{len(bad)} non-positive value(s) in a series measured in '{units}'. Kept as published; "
            "check whether these are genuine (e.g. negative WTI oil price on 2020-04-20).",
            observation_date=bad.index[-1].date(),
            context={"dates": [d.date().isoformat() for d in bad.index[-10:]]},
        )
    ]


def metadata_mismatch(catalog_freq: str, catalog_units: str, src_freq_short: str | None, src_units: str | None) -> list[Finding]:
    out = []
    if src_freq_short and src_freq_short.lower()[0] != catalog_freq:
        out.append(
            Finding(
                "metadata_mismatch",
                "warning",
                f"Catalog frequency '{catalog_freq}' differs from source frequency '{src_freq_short}'. "
                "The source's metadata is used.",
            )
        )
    if src_units and catalog_units and src_units.strip().lower() != catalog_units.strip().lower():
        out.append(
            Finding(
                "metadata_mismatch",
                "info",
                f"Catalog units '{catalog_units}' differ from source units '{src_units}'. The source's units are displayed.",
            )
        )
    return out


def run_checks(
    rows: list[RawObservation],
    current: pd.Series,
    *,
    vintage: bool,
    frequency: str | None,
    units: str | None,
) -> list[Finding]:
    findings = find_duplicates(rows, vintage)
    findings += find_missing_values(current)
    findings += find_gaps(current, frequency)
    findings += find_outliers(current, units)
    findings += find_unexpected_values(current.dropna(), units)
    return findings
