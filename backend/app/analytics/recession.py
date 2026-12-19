"""Recession monitoring panel.

Each signal states its rule explicitly. These are *indicators*: historical warning signs,
not predictions. The panel never combines them into a single "recession call".
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pandas as pd

Loader = Callable[[str], pd.Series]

EXPLANATIONS = {
    "indicator": "A recession indicator is a data series that has historically moved in a characteristic way before or early in recessions. It can give false signals and its lead time varies.",
    "probability": "A recession probability is the output of a statistical model. It reflects the model's assumptions and the data it uses, and it is revised.",
    "confirmed": "A confirmed recession is a period dated by the NBER Business Cycle Dating Committee, usually announced many months after it began.",
    "slowdown": "A general slowdown is weaker growth that does not necessarily become a recession (e.g. the 2015-16 manufacturing slowdown, or early 2022 when real GDP fell for two quarters but the NBER did not declare a recession).",
}


def _last(s: pd.Series) -> tuple[str | None, float | None]:
    x = s.dropna()
    if x.empty:
        return None, None
    return x.index[-1].date().isoformat(), float(x.iloc[-1])


def curve_signal(s: pd.Series, name: str, key: str) -> dict[str, Any]:
    date, val = _last(s)
    sig: dict[str, Any] = {"key": key, "name": name, "date": date, "value": val, "units": "pp"}
    if val is None:
        return {**sig, "state": "unavailable"}
    x = s.dropna()
    last_year = x[x.index > x.index[-1] - pd.DateOffset(years=1)]
    last_2y = x[x.index > x.index[-1] - pd.DateOffset(years=2)]
    inverted_days = int((last_year < 0).sum())
    if val < 0:
        state, level = "inverted", "warning"
    elif (last_2y < 0).any():
        state, level = "re-steepened after inversion", "watch"
    else:
        state, level = "positive slope", "normal"
    return {
        **sig,
        "state": state,
        "level": level,
        "detail": f"{inverted_days} trading days inverted in the past 12 months.",
        "rule": "Inverted when the spread is below zero. Re-steepening after an inversion has often occurred shortly before past recessions began.",
    }


def sahm_signal(s: pd.Series) -> dict[str, Any]:
    date, val = _last(s)
    sig: dict[str, Any] = {"key": "sahm_rule_realtime", "name": "Sahm rule (real-time)", "date": date, "value": val, "units": "pp"}
    if val is None:
        return {**sig, "state": "unavailable"}
    if val >= 0.5:
        state, level = "triggered (>= 0.50)", "warning"
    elif val >= 0.3:
        state, level = "elevated (0.30-0.49)", "watch"
    else:
        state, level = "not triggered", "normal"
    return {**sig, "state": state, "level": level,
            "rule": "Triggered when the 3-month average unemployment rate is 0.50 pp or more above its low of the prior 12 months (Claudia Sahm's rule)."}


def claims_signal(s: pd.Series) -> dict[str, Any]:
    x = s.dropna()
    sig: dict[str, Any] = {"key": "initial_claims", "name": "Initial jobless claims (4-week avg vs 52-week low)", "units": "%"}
    if len(x) < 56:
        return {**sig, "state": "unavailable"}
    avg4 = x.rolling(4).mean().dropna()
    latest = float(avg4.iloc[-1])
    low52 = float(avg4.iloc[-52:].min())
    rise = (latest / low52 - 1) * 100
    if rise >= 20:
        state, level = "rising sharply", "warning"
    elif rise >= 10:
        state, level = "rising", "watch"
    else:
        state, level = "near cycle low", "normal"
    return {**sig, "date": avg4.index[-1].date().isoformat(), "value": rise, "state": state, "level": level,
            "detail": f"4-week average {latest:,.0f} vs 52-week low {low52:,.0f}.",
            "rule": "Platform heuristic (not an official rule): watch when the 4-week average is 10% or more above its 52-week low, warning at 20%."}


def unemployment_signal(s: pd.Series) -> dict[str, Any]:
    x = s.dropna()
    sig: dict[str, Any] = {"key": "unemployment_rate", "name": "Unemployment rate vs 12-month low", "units": "pp"}
    if len(x) < 13:
        return {**sig, "state": "unavailable"}
    latest = float(x.iloc[-1])
    low = float(x.iloc[-13:-1].min())
    diff = latest - low
    level = "warning" if diff >= 0.5 else "watch" if diff >= 0.3 else "normal"
    state = {"warning": "up 0.5 pp or more", "watch": "up 0.3-0.4 pp", "normal": "near its 12-month low"}[level]
    return {**sig, "date": x.index[-1].date().isoformat(), "value": diff, "state": state, "level": level,
            "detail": f"Latest {latest:.1f}% vs 12-month low {low:.1f}%.",
            "rule": "Platform heuristic based on the monthly rate (the Sahm rule uses a 3-month average)."}


def probability_signal(s: pd.Series) -> dict[str, Any]:
    date, val = _last(s)
    sig: dict[str, Any] = {"key": "recession_probability", "name": "Smoothed recession probability (Chauvet-Piger model)", "date": date, "value": val, "units": "%"}
    if val is None:
        return {**sig, "state": "unavailable"}
    level = "warning" if val >= 50 else "watch" if val >= 20 else "normal"
    return {**sig, "state": f"{val:.1f}% model probability", "level": level,
            "rule": "Model estimate of whether the economy was already in recession in that month (published with a lag). It is a probability, not an observation."}


def nber_signal(s: pd.Series) -> dict[str, Any]:
    date, val = _last(s)
    sig: dict[str, Any] = {"key": "nber_recession", "name": "NBER-confirmed recession", "date": date, "value": val, "units": "flag"}
    if val is None:
        return {**sig, "state": "unavailable"}
    return {**sig, "state": "in a confirmed recession" if val >= 1 else "no confirmed recession", "level": "warning" if val >= 1 else "normal",
            "rule": "NBER announces peaks and troughs months after the fact, so this cannot show a recession that has only just started."}


def recession_panel(load: Loader) -> dict[str, Any]:
    signals = [
        curve_signal(load("spread_10y_3m"), "Yield curve: 10-year minus 3-month", "spread_10y_3m"),
        curve_signal(load("spread_10y_2y"), "Yield curve: 10-year minus 2-year", "spread_10y_2y"),
        sahm_signal(load("sahm_rule_realtime")),
        unemployment_signal(load("unemployment_rate")),
        claims_signal(load("initial_claims")),
        probability_signal(load("recession_probability")),
        nber_signal(load("nber_recession")),
    ]
    counts = {lvl: sum(1 for s in signals if s.get("level") == lvl) for lvl in ("warning", "watch", "normal")}
    counts["unavailable"] = sum(1 for s in signals if s.get("state") == "unavailable")
    return {
        "signals": signals,
        "counts": counts,
        "explanations": EXPLANATIONS,
        "disclaimer": "These signals summarize historical warning signs. None of them, alone or together, definitively predicts a recession.",
    }
