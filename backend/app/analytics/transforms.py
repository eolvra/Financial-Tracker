"""Derived calculations. Every output of this module is a *derived* value and is labelled
as such by the API.

Periods are matched by calendar date, never by row position, so gaps in the source data
cannot silently shift a comparison.
"""
from __future__ import annotations

import pandas as pd

TRANSFORMS = {
    "level": "Level as published",
    "yoy_pct": "Year-over-year % change",
    "yoy_diff": "Year-over-year change (units)",
    "period_pct": "Change from previous period, %",
    "period_diff": "Change from previous period (units)",
    "annualized_pct": "Change from previous period, annualized %",
    "index_100": "Rebased: first value in range = 100",
    "cumulative_pct": "Cumulative % change since start of range",
}

# Tolerance when looking for the matching observation one year (or one period) earlier.
_TOLERANCE = {"d": pd.Timedelta(days=6), "w": pd.Timedelta(days=3), "m": pd.Timedelta(days=0),
              "q": pd.Timedelta(days=0), "a": pd.Timedelta(days=0)}
_PERIOD = {"d": pd.DateOffset(days=1), "w": pd.DateOffset(weeks=1), "m": pd.DateOffset(months=1),
           "q": pd.DateOffset(months=3), "a": pd.DateOffset(years=1)}
_PERIODS_PER_YEAR = {"d": 252, "w": 52, "m": 12, "q": 4, "a": 1}


def value_at_offset(s: pd.Series, offset: pd.DateOffset, freq: str) -> pd.Series:
    """For each date t, the value at (t - offset), matched within the frequency tolerance.

    Returns NaN where no observation exists close enough - never an interpolated value.
    """
    x = s.dropna()
    if x.empty:
        return pd.Series(index=s.index, dtype=float)
    target = pd.DataFrame({"orig": s.index, "target": s.index - offset}).sort_values("target")
    base = pd.DataFrame({"base_date": x.index, "base": x.values})
    merged = pd.merge_asof(
        target,
        base,
        left_on="target",
        right_on="base_date",
        direction="backward",
        tolerance=_TOLERANCE.get(freq, pd.Timedelta(0)),
    ).set_index("orig")
    out = merged["base"].reindex(s.index)
    out.index.name = s.index.name
    return out


def previous_period(s: pd.Series, freq: str) -> pd.Series:
    if freq == "d":
        # Previous *available* observation (markets skip weekends/holidays).
        return s.dropna().shift(1).reindex(s.index)
    return value_at_offset(s, _PERIOD[freq], freq)


def apply_transform(s: pd.Series, transform: str, freq: str) -> pd.Series:
    if transform not in TRANSFORMS:
        raise ValueError(f"Unknown transform '{transform}'. Options: {', '.join(TRANSFORMS)}")
    if s.empty or transform == "level":
        return s
    if transform in ("yoy_pct", "yoy_diff"):
        prior = value_at_offset(s, pd.DateOffset(years=1), freq)
        return (s / prior - 1) * 100 if transform == "yoy_pct" else s - prior
    if transform in ("period_pct", "period_diff", "annualized_pct"):
        prior = previous_period(s, freq)
        if transform == "period_diff":
            return s - prior
        ratio = s / prior
        if transform == "period_pct":
            return (ratio - 1) * 100
        return (ratio ** _PERIODS_PER_YEAR.get(freq, 1) - 1) * 100
    first = s.dropna()
    if first.empty:
        return s
    base = first.iloc[0]
    if transform == "index_100":
        return s / base * 100
    return (s / base - 1) * 100  # cumulative_pct


def is_rate_like(units: str | None) -> bool:
    """Rates/spreads should be compared in percentage-point differences, not % changes."""
    if not units:
        return False
    u = units.lower()
    return "percent" in u or "percentage point" in u or u.strip() in ("%", "pp")
