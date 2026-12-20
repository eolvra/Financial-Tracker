import datetime as dt

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.analytics.cycles import compare_cycles, recession_periods
from app.analytics.finance import amortization_summary, purchasing_power
from app.analytics.recession import recession_panel
from app.analytics.stats import correlation, summarize
from app.analytics.transforms import apply_transform
from app.analytics.callouts import RULES
from app.api.service import (
    callouts_for,
    full_series,
    get_indicator,
    indicator_card,
    indicator_meta,
    indicators_by_key,
    points,
    series_for_key,
)
from app.catalog import load_dashboards, load_indicators
from app.db import get_db

router = APIRouter(tags=["dashboards"])

CURVE = [("1M", "ust_1m", 1 / 12), ("3M", "ust_3m", 0.25), ("6M", "ust_6m", 0.5), ("1Y", "ust_1y", 1),
         ("2Y", "ust_2y", 2), ("3Y", "ust_3y", 3), ("5Y", "ust_5y", 5), ("7Y", "ust_7y", 7),
         ("10Y", "ust_10y", 10), ("20Y", "ust_20y", 20), ("30Y", "ust_30y", 30)]


@router.get("/dashboards/landing")
def landing(db: Session = Depends(get_db)):
    groups = load_dashboards().get("landing", [])
    keys = sorted({k for g in groups for k in g["indicators"]})
    inds = indicators_by_key(db, keys)
    out_groups = []
    for g in groups:
        cards = [indicator_card(db, inds[k], spark_years=3) for k in g["indicators"] if k in inds]
        out_groups.append({"title": g["title"], "cards": cards, "callouts": callouts_for(db, cards, inds, 3)})
    # Headline call-outs draw on every dashboard indicator, not only the landing cards.
    all_keys = sorted({k for d in load_dashboards()["dashboards"] for s in d["sections"] for k in s["indicators"]})
    all_inds = indicators_by_key(db, all_keys)
    all_cards = [indicator_card(db, all_inds[k], spark_years=1) for k in all_keys if k in all_inds]
    top = [c for c in callouts_for(db, all_cards, all_inds, 8) if c["kind"] != "data"]
    return {"groups": out_groups, "callouts": top, "callout_rules": RULES}


@router.get("/dashboards/{slug}")
def dashboard(slug: str, db: Session = Depends(get_db)):
    dash = next((d for d in load_dashboards()["dashboards"] if d["slug"] == slug), None)
    if not dash:
        raise HTTPException(404, f"Unknown dashboard '{slug}'")
    keys = sorted({k for s in dash["sections"] for k in s["indicators"]})
    inds = indicators_by_key(db, keys)
    sections = []
    all_cards = []
    for s in dash["sections"]:
        cards = [indicator_card(db, inds[k]) for k in s["indicators"] if k in inds]
        all_cards.extend(cards)
        sections.append({
            "id": s["id"], "title": s["title"], "widget": s.get("widget"), "cards": cards,
            "callouts": callouts_for(db, cards, inds, 3),
        })
    unique = list({c["key"]: c for c in all_cards}.values())
    return {k: dash[k] for k in ("slug", "title", "short_title", "purpose")} | {
        "sections": sections, "callouts": callouts_for(db, unique, inds, 5), "callout_rules": RULES}


def _value_on_or_before(s: pd.Series, when: pd.Timestamp, max_days: int = 10) -> tuple[str | None, float | None]:
    x = s.dropna()
    if x.empty:
        return None, None
    x = x[(x.index <= when) & (x.index > when - pd.Timedelta(days=max_days))]
    if x.empty:
        return None, None
    return x.index[-1].date().isoformat(), float(x.iloc[-1])


@router.get("/markets/yield-curve")
def yield_curve(compare: str = Query("1m,1y,2y"), db: Session = Depends(get_db)):
    """Treasury curve on the latest common date and on comparison dates (months/years ago)."""
    series = {key: series_for_key(db, key) for _, key, _ in CURVE}
    tenyear = series["ust_10y"].dropna()
    if tenyear.empty:
        return {"available": False, "curves": []}
    latest = tenyear.index[-1]
    offsets = {"latest": pd.DateOffset(0)}
    for c in compare.split(","):
        c = c.strip().lower()
        if c.endswith("m") and c[:-1].isdigit():
            offsets[c] = pd.DateOffset(months=int(c[:-1]))
        elif c.endswith("y") and c[:-1].isdigit():
            offsets[c] = pd.DateOffset(years=int(c[:-1]))
    curves = []
    for label, off in offsets.items():
        when = latest - off
        pts = []
        for tenor, key, years in CURVE:
            d, v = _value_on_or_before(series[key], when)
            pts.append({"tenor": tenor, "years": years, "key": key, "date": d, "value": v})
        curves.append({"label": "Latest" if label == "latest" else f"{label} ago", "target_date": when.date().isoformat(), "points": pts})
    return {"available": True, "as_of": latest.date().isoformat(), "curves": curves,
            "source": "U.S. Treasury constant-maturity yields via FRED (H.15)"}


@router.get("/currency/compare")
def fx_compare(keys: str | None = None, start: dt.date | None = None, db: Session = Depends(get_db)):
    """Value of one U.S. dollar in each currency, rebased to 100 at the start date.

    Above 100 = the dollar buys more of that currency than at the start (dollar
    appreciated / that currency depreciated against the dollar).
    """
    defs = load_indicators()
    wanted = keys.split(",") if keys else [k for k, d in defs.items() if d.category == "fx"]
    inds = indicators_by_key(db, wanted)
    start_ts = pd.Timestamp(start) if start else pd.Timestamp.today() - pd.DateOffset(years=10)
    out = []
    for k in wanted:
        ind, d = inds.get(k), defs.get(k)
        if not ind or not d or d.category != "fx":
            continue
        s = full_series(db, ind)
        usd = 1 / s if d.fx_quote == "usd_per_foreign" else s  # foreign currency per USD
        w = usd[usd.index >= start_ts].dropna()
        entry = {"key": k, "name": ind.name, "geography": ind.geography_code, "quote": d.fx_quote,
                 "units": ind.units, "status": ind.quality_status.value, "last_updated": ind.last_successful_update.isoformat() if ind.last_successful_update else None}
        if w.empty:
            out.append({**entry, "points": [], "change_pct": None})
            continue
        rebased = w / w.iloc[0] * 100
        weekly = rebased.resample("W-FRI").last().dropna()
        out.append({**entry, "start_date": w.index[0].date().isoformat(), "end_date": w.index[-1].date().isoformat(),
                    "change_pct": float(rebased.iloc[-1] - 100), "points": points(weekly),
                    "start_rate": float(w.iloc[0]), "rates": points(w.resample("W-FRI").last().dropna())})
    return {"basis": "Foreign currency per U.S. dollar, start = 100 (weekly, Friday close). Above 100 = the dollar has appreciated against that currency.",
            "value_type": "derived", "series": out}


@router.get("/inflation/categories")
def category_inflation(years: int = Query(10, ge=1, le=40), db: Session = Depends(get_db)):
    defs = load_indicators()
    keys = ["cpi", "core_cpi"] + [k for k, d in defs.items() if d.category == "inflation_categories"]
    inds = indicators_by_key(db, keys)
    rows = []
    for k in keys:
        ind = inds.get(k)
        if not ind:
            continue
        s = full_series(db, ind).dropna()
        row = {"key": k, "name": ind.name, "status": ind.quality_status.value}
        if s.empty:
            rows.append({**row, "available": False})
            continue
        yoy = apply_transform(s, "yoy_pct", "m").dropna()
        start = s.index[-1] - pd.DateOffset(years=years)
        base = s[s.index == start]
        row.update({
            "available": True, "latest_date": s.index[-1].date().isoformat(),
            "yoy_pct": float(yoy.iloc[-1]) if len(yoy) else None,
            "cumulative_pct": float(s.iloc[-1] / base.iloc[0] * 100 - 100) if len(base) else None,
            "cumulative_from": start.date().isoformat() if len(base) else None,
            "annualized_pct": float(((s.iloc[-1] / base.iloc[0]) ** (1 / years) - 1) * 100) if len(base) else None,
        })
        rows.append(row)
    return {"years": years, "value_type": "derived",
            "note": "Year-over-year % is the change over the latest 12 months. Cumulative % is the total price change over the whole period - not an annual rate.",
            "categories": rows}


@router.get("/inflation/wages-vs-prices")
def wages_vs_prices(start: dt.date | None = None, db: Session = Depends(get_db)):
    wages, cpi = series_for_key(db, "avg_hourly_earnings").dropna(), series_for_key(db, "cpi").dropna()
    if wages.empty or cpi.empty:
        return {"available": False}
    s0 = pd.Timestamp(start) if start else max(wages.index[0], cpi.index[0])
    df = pd.concat([wages, cpi], axis=1, keys=["wages", "cpi"], join="inner").dropna()
    df = df[df.index >= s0]
    if df.empty:
        return {"available": False}
    rebased = df / df.iloc[0] * 100
    real = df["wages"] / df["cpi"]
    real_idx = real / real.iloc[0] * 100
    return {
        "available": True, "start": df.index[0].date().isoformat(), "value_type": "derived",
        "wages_index": points(rebased["wages"]), "prices_index": points(rebased["cpi"]), "real_wage_index": points(real_idx),
        "note": "Nominal average hourly earnings and CPI-U both rebased to 100 at the start. Real wage index = wages deflated by CPI-U. Averages are affected by changes in the mix of jobs.",
    }


@router.get("/economy/recession-panel")
def recession(db: Session = Depends(get_db)):
    panel = recession_panel(lambda k: series_for_key(db, k))
    panel["recessions"] = recession_periods()
    return panel


@router.get("/analytics/summary/{key}")
def analytics_summary(key: str, db: Session = Depends(get_db)):
    ind = get_indicator(db, key)
    meta = indicator_meta(ind)
    return summarize(full_series(db, ind), meta["frequency_code"], ind.units)


@router.get("/analytics/cycles")
def cycles(key: str, periods: str = "rec_2001,rec_2007,rec_2020", months_before: int = 12, months_after: int = 36,
           db: Session = Depends(get_db)):
    ind = get_indicator(db, key)
    res = compare_cycles(full_series(db, ind), periods.split(","), units=ind.units,
                         months_before=months_before, months_after=months_after)
    return {"indicator": indicator_meta(ind), "value_type": "derived", **res}


@router.get("/analytics/correlation")
def corr(a: str, b: str, transform: str = "level", db: Session = Depends(get_db)):
    ia, ib = get_indicator(db, a), get_indicator(db, b)
    sa = apply_transform(full_series(db, ia), transform, indicator_meta(ia)["frequency_code"])
    sb = apply_transform(full_series(db, ib), transform, indicator_meta(ib)["frequency_code"])
    return {"a": a, "b": b, "transform": transform, **correlation(sa, sb)}


@router.get("/calculators/purchasing-power")
def calc_purchasing_power(amount: float, from_date: dt.date, to_date: dt.date | None = None,
                          index: str = "cpi", db: Session = Depends(get_db)):
    if index not in ("cpi", "core_cpi", "pce_price"):
        raise HTTPException(400, "index must be cpi, core_cpi or pce_price")
    ind = get_indicator(db, index)
    s = full_series(db, ind)
    if s.dropna().empty:
        raise HTTPException(409, f"{ind.name} has not been loaded yet. Run a data refresh.")
    to = to_date or s.dropna().index[-1].date()
    try:
        res = purchasing_power(amount, s, from_date.isoformat(), to.isoformat())
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {**res, "index": indicator_meta(ind)["name"], "value_type": "derived",
            "note": "Uses the published monthly index value for each month (no interpolation). The latest month may be revised."}


@router.get("/calculators/mortgage")
def calc_mortgage(price: float, down_payment: float, rate: float | None = None, years: int = 30,
                  extra_monthly: float = 0.0, property_tax_annual: float = 0.0, insurance_annual: float = 0.0,
                  db: Session = Depends(get_db)):
    if down_payment > price:
        raise HTTPException(400, "Down payment cannot exceed the price")
    rate_source = "user input"
    if rate is None:
        key = "mortgage_15y" if years <= 15 else "mortgage_30y"
        s = series_for_key(db, key).dropna()
        if s.empty:
            raise HTTPException(409, "No mortgage rate loaded; enter a rate.")
        rate = float(s.iloc[-1])
        rate_source = f"Freddie Mac PMMS {years}-year average for week of {s.index[-1].date()}"
    am = amortization_summary(price - down_payment, rate, years, extra_monthly)
    escrow = (property_tax_annual + insurance_annual) / 12
    return {"value_type": "hypothetical", "rate": rate, "rate_source": rate_source, "loan_amount": price - down_payment,
            "monthly_escrow": escrow, "monthly_total": am["monthly_payment"] + extra_monthly + escrow, **am,
            "note": "Hypothetical calculation. Excludes PMI, HOA dues, maintenance and closing costs unless entered. Not financial advice."}
