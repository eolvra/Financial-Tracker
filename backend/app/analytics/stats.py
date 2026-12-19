"""Historical context for a series: where the latest reading sits versus history."""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats as sps

from app.analytics.transforms import apply_transform, is_rate_like, value_at_offset

HORIZONS = {  # label -> offset
    "1m": pd.DateOffset(months=1),
    "3m": pd.DateOffset(months=3),
    "1y": pd.DateOffset(years=1),
    "5y": pd.DateOffset(years=5),
}


def _f(x: Any) -> float | None:
    if x is None:
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) or math.isinf(v) else v


def percentile_rank(values: pd.Series, x: float) -> float | None:
    v = values.dropna()
    if v.empty or x is None:
        return None
    return float(sps.percentileofscore(v.values, x, kind="mean"))


def classify_percentile(p: float | None) -> str | None:
    if p is None:
        return None
    if p >= 90:
        return "very high"
    if p >= 75:
        return "high"
    if p > 25:
        return "normal"
    if p > 10:
        return "low"
    return "very low"


def _lookback(s: pd.Series, offset: pd.DateOffset, freq: str) -> tuple[str | None, float | None]:
    """Value at (latest date - offset).

    Monthly/quarterly/annual series use the exact period; daily/weekly series use the
    last observation on or up to a few days before the target date (weekends, holidays).
    """
    x = s.dropna()
    if x.empty:
        return None, None
    target = x.index[-1] - offset
    if freq in ("m", "q", "a"):
        cand = x[x.index == target]
    else:
        window = pd.Timedelta(days=7 if freq == "d" else 10)
        cand = x[(x.index <= target) & (x.index > target - window)]
    if cand.empty:
        return None, None
    return cand.index[-1].date().isoformat(), _f(cand.iloc[-1])


def _primary_window(hist: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    for k, label in (("20y", "20 years"), ("10y", "10 years")):
        if k in hist:
            return label, hist[k]
    return f"history since {hist['full']['start'][:4]}", hist["full"]


def summarize(s: pd.Series, freq: str, units: str | None = None, basis: str = "level") -> dict[str, Any]:
    x = s.dropna()
    if x.empty:
        return {"available": False}
    latest_date, latest = x.index[-1], float(x.iloc[-1])
    rate_like = is_rate_like(units)
    out: dict[str, Any] = {
        "available": True,
        "latest": latest,
        "latest_date": latest_date.date().isoformat(),
        "first_date": x.index[0].date().isoformat(),
        "n_obs": int(len(x)),
        "change_basis": "percentage points" if rate_like else "percent",
        "changes": {},
    }
    prev = x.iloc[-2] if len(x) > 1 else None
    out["previous"] = _f(prev)
    out["previous_date"] = x.index[-2].date().isoformat() if len(x) > 1 else None
    for label, off in HORIZONS.items():
        d, v = _lookback(x, off, freq)
        if v is None:
            continue
        change = latest - v
        pct = (latest / v - 1) * 100 if (v not in (0, None) and not rate_like and v > 0) else None
        out["changes"][label] = {"from_date": d, "from_value": v, "abs": _f(change), "pct": _f(pct)}
    if prev is not None:
        out["changes"]["prev"] = {
            "from_date": out["previous_date"],
            "from_value": _f(prev),
            "abs": _f(latest - prev),
            "pct": _f((latest / prev - 1) * 100) if (not rate_like and prev and prev > 0) else None,
        }

    def window_stats(w: pd.Series) -> dict[str, Any]:
        return {
            "start": w.index[0].date().isoformat(),
            "n": int(len(w)),
            "mean": _f(w.mean()),
            "median": _f(w.median()),
            "std": _f(w.std()),
            "min": _f(w.min()),
            "min_date": w.idxmin().date().isoformat(),
            "max": _f(w.max()),
            "max_date": w.idxmax().date().isoformat(),
            "percentile": _f(percentile_rank(w, latest)),
            "zscore": _f((latest - w.mean()) / w.std()) if w.std() else None,
            "classification": classify_percentile(percentile_rank(w, latest)),
        }

    windows: dict[str, Any] = {"full": window_stats(x)}
    for years in (10, 20, 30):
        start = latest_date - pd.DateOffset(years=years)
        if x.index[0] <= start + pd.DateOffset(days=31):
            windows[f"{years}y"] = window_stats(x[x.index > start])
    out["history"] = windows

    # Trend over ~3 months, judged against how much this series normally moves in 3 months.
    # For positive level series (prices, FX, dollar amounts) moves are measured in percent so that
    # decades when the series was much smaller do not make today's moves look outsized; rates and
    # spreads use percentage-point moves. "Typical" is the median absolute move over the last
    # 10 years (or the full record if shorter).
    d3, v3 = _lookback(x, HORIZONS["3m"], freq)
    if v3 is not None:
        base = value_at_offset(x, HORIZONS["3m"], freq)
        pct_basis = (not rate_like) and bool((x > 0).all())
        moves = ((x / base - 1) * 100 if pct_basis else (x - base)).dropna()
        moves = moves[moves.index > latest_date - pd.DateOffset(years=10)]
        typical = float(moves.abs().median()) if len(moves) > 10 else None
        delta = latest - v3
        delta_basis = (latest / v3 - 1) * 100 if pct_basis and v3 else delta
        if typical:
            if abs(delta_basis) < 0.5 * typical:
                trend = "flat"
            else:
                trend = "rising" if delta > 0 else "falling"
            out["trend_3m"] = {
                "direction": trend,
                "change": _f(delta),
                "move_basis": "percent" if pct_basis else "level",
                "move": _f(delta_basis),
                "typical_3m_move": _f(typical),
                "rule": "Rising/falling if the 3-month move exceeds half the median absolute 3-month move over the last 10 years"
                        + (" (moves measured in percent)." if pct_basis else "."),
            }
    out["percentile_basis"] = "level"
    if basis == "yoy" and not rate_like:
        yoy = apply_transform(x, "yoy_pct", freq).dropna()
        if len(yoy) >= 3:
            ylatest = float(yoy.iloc[-1])
            yhist: dict[str, Any] = {"full": window_stats_for(yoy, ylatest)}
            ylast = yoy.index[-1]
            for years in (10, 20, 30):
                start = ylast - pd.DateOffset(years=years)
                if yoy.index[0] <= start + pd.DateOffset(days=31):
                    yhist[f"{years}y"] = window_stats_for(yoy[yoy.index > start], ylatest)
            out["yoy"] = {"latest": ylatest, "date": ylast.date().isoformat(), "history": yhist}
            out["percentile_basis"] = "yoy"
    out["interpretation"] = interpret(out)
    return out


def window_stats_for(w: pd.Series, latest: float) -> dict[str, Any]:
    p = percentile_rank(w, latest)
    return {
        "start": w.index[0].date().isoformat(), "n": int(len(w)), "mean": _f(w.mean()), "median": _f(w.median()),
        "min": _f(w.min()), "min_date": w.idxmin().date().isoformat(),
        "max": _f(w.max()), "max_date": w.idxmax().date().isoformat(),
        "percentile": _f(p), "classification": classify_percentile(p),
    }


def interpret(summary: dict[str, Any]) -> str | None:
    """Plain-English, rule-based description. States facts about history only - no forecasts."""
    if not summary.get("available"):
        return None
    if summary.get("percentile_basis") == "yoy":
        y = summary["yoy"]
        label, w = _primary_window(y["history"])
        p, cls = w.get("percentile"), w.get("classification")
        if p is None:
            return None
        parts = [
            f"Over the latest 12 months it changed {y['latest']:+.1f}%. That pace is faster than about {p:.0f}% of "
            f"12-month changes over the past {label} "
            f"({'historically ' + cls if cls != 'normal' else 'within the normal middle range'}). "
            "This series trends over time, so its pace of change is compared rather than its level."
        ]
    else:
        label, w = _primary_window(summary["history"])
        p, cls = w.get("percentile"), w.get("classification")
        if p is None:
            return None
        parts = [
            f"The latest reading is higher than about {p:.0f}% of observations over the past {label} "
            f"({'historically ' + cls if cls != 'normal' else 'within the normal middle range'})."
        ]
    tr = summary.get("trend_3m")
    if tr:
        if tr["direction"] == "flat":
            parts.append("It has been broadly flat over the last three months.")
        else:
            parts.append(f"It has been {tr['direction']} over the last three months.")
    return " ".join(parts)


def correlation(a: pd.Series, b: pd.Series, *, freq: str = "M") -> dict[str, Any]:
    """Correlation of two series on a common (period-end) frequency. Descriptive only."""
    df = pd.concat([a.resample(freq).last(), b.resample(freq).last()], axis=1, join="inner").dropna()
    if len(df) < 12:
        return {"n": int(len(df)), "pearson": None, "spearman": None}
    return {
        "n": int(len(df)),
        "start": df.index[0].date().isoformat(),
        "end": df.index[-1].date().isoformat(),
        "pearson": _f(df.iloc[:, 0].corr(df.iloc[:, 1])),
        "spearman": _f(df.iloc[:, 0].corr(df.iloc[:, 1], method="spearman")),
        "caveat": "Correlation describes co-movement only. It does not show that one series causes the other.",
    }


def downsample_for_sparkline(s: pd.Series, points: int = 120) -> list[list]:
    x = s.dropna()
    if x.empty:
        return []
    if len(x) > points:
        idx = np.linspace(0, len(x) - 1, points).round().astype(int)
        x = x.iloc[np.unique(idx)]
    return [[d.date().isoformat(), float(v)] for d, v in x.items()]
