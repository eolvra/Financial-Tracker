"""Personal decision tools (Phase 5). Hypothetical calculations, not financial advice.

Each tool takes the user's numbers. Where a sensible starting value exists in the loaded data
(mortgage rates, SOFR, inflation, rent and home-price growth, savings rates) /calculators/defaults
returns it with its source and date, and the page fills it in; the user can change any of them.
Growth and return figures are assumptions about the future, and are labelled as such.
"""
from __future__ import annotations

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.analytics.finance import emergency_fund, fixed_vs_arm, refinance, rent_vs_buy, savings_vs_inflation
from app.api.service import series_for_key
from app.db import get_db

router = APIRouter(prefix="/calculators", tags=["decisions"])
NOTE = "Hypothetical calculation from the numbers entered. Not financial advice; it does not know your full situation."


def _latest(db: Session, key: str) -> tuple[float, str] | None:
    s = series_for_key(db, key).dropna()
    if s.empty:
        return None
    return float(s.iloc[-1]), s.index[-1].date().isoformat()


def _growth(db: Session, key: str, years: int) -> tuple[float, str, str] | None:
    """Annualized % change over the last `years` years (published values only)."""
    s = series_for_key(db, key).dropna()
    if s.empty:
        return None
    end = s.index[-1]
    prior = s[s.index <= end - pd.DateOffset(years=years)]
    if prior.empty or prior.index[-1] < end - pd.DateOffset(years=years, days=45):
        return None
    v = ((s.iloc[-1] / prior.iloc[-1]) ** (1 / years) - 1) * 100
    return float(v), prior.index[-1].date().isoformat(), end.date().isoformat()


@router.get("/defaults")
def defaults(db: Session = Depends(get_db)):
    out: dict[str, dict] = {}

    def put(name: str, key: str, label: str, kind: str = "data"):
        v = _latest(db, key)
        if v:
            out[name] = {"value": round(v[0], 3), "as_of": v[1], "source": label, "kind": kind}

    put("mortgage_30y", "mortgage_30y", "Freddie Mac 30-year average (PMMS)")
    put("mortgage_15y", "mortgage_15y", "Freddie Mac 15-year average (PMMS)")
    put("sofr_30d", "sofr_30d", "30-day average SOFR (New York Fed)")
    put("ust_10y", "ust_10y", "10-year Treasury yield")
    put("breakeven_10y", "breakeven_10y", "Market-implied inflation, next 10 years (10-year breakeven)")
    put("deposit_rate_savings", "deposit_rate_savings", "FDIC national average savings rate")
    put("unemployment_duration_median", "unemployment_duration_median", "Median weeks unemployed (BLS)")
    for name, key, yrs, label in [
        ("cpi_yoy", "cpi", 1, "Consumer prices, last 12 months (CPI-U)"),
        ("rent_growth_10y", "cpi_rent", 10, "Rent of primary residence (CPI), average per year over 10 years"),
        ("home_growth_10y", "case_shiller_national", 10, "S&P CoreLogic Case-Shiller national index, average per year over 10 years"),
    ]:
        g = _growth(db, key, yrs)
        if g:
            out[name] = {"value": round(g[0], 2), "as_of": g[2], "from": g[1], "source": label,
                         "kind": "derived" if yrs == 1 else "history"}
    return {"defaults": out,
            "note": "Starting values from the latest loaded data. Past growth is not a forecast: change any value to test other assumptions."}


@router.get("/rent-vs-buy")
def calc_rent_vs_buy(price: float = Query(..., gt=0), down_payment: float = Query(..., ge=0), rate: float = Query(..., ge=0, le=25),
                     loan_years: int = Query(30, ge=5, le=40), horizon_years: int = Query(10, ge=1, le=40),
                     rent_monthly: float = Query(..., ge=0), rent_growth: float = Query(3.0, ge=-10, le=20),
                     home_growth: float = Query(3.0, ge=-20, le=20), invest_return: float = Query(4.0, ge=-10, le=20),
                     property_tax_pct: float = Query(1.1, ge=0, le=5), insurance_annual: float = Query(1800, ge=0),
                     maintenance_pct: float = Query(1.0, ge=0, le=5), hoa_monthly: float = Query(0, ge=0),
                     closing_buy_pct: float = Query(3.0, ge=0, le=10), closing_sell_pct: float = Query(6.0, ge=0, le=12)):
    try:
        r = rent_vs_buy(price=price, down_payment=down_payment, rate_pct=rate, loan_years=loan_years, horizon_years=horizon_years,
                        rent_monthly=rent_monthly, rent_growth_pct=rent_growth, home_growth_pct=home_growth,
                        invest_return_pct=invest_return, property_tax_pct=property_tax_pct, insurance_annual=insurance_annual,
                        maintenance_pct=maintenance_pct, hoa_monthly=hoa_monthly, closing_buy_pct=closing_buy_pct,
                        closing_sell_pct=closing_sell_pct)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {**r, "value_type": "hypothetical", "note": NOTE + " Ignores income-tax effects (mortgage-interest deduction, "
            "capital-gains exclusion) and assumes the renter really invests the difference every month."}


@router.get("/fixed-vs-arm")
def calc_fixed_vs_arm(loan: float = Query(..., gt=0), fixed_rate: float = Query(..., ge=0, le=25), arm_rate: float = Query(..., ge=0, le=25),
                      years: int = Query(30, ge=10, le=40), fixed_years: int = Query(5, ge=1, le=10),
                      margin: float = Query(2.75, ge=0, le=6), index_now: float = Query(..., ge=0, le=20),
                      horizon_years: int = Query(10, ge=1, le=40), first_cap: float = Query(2.0, ge=0, le=6),
                      periodic_cap: float = Query(1.0, ge=0, le=6), lifetime_cap: float = Query(5.0, ge=0, le=10),
                      reset_months: int = Query(6, ge=1, le=12)):
    r = fixed_vs_arm(loan=loan, fixed_rate_pct=fixed_rate, arm_start_rate_pct=arm_rate, years=years, fixed_years=fixed_years,
                     margin_pct=margin, index_now_pct=index_now, horizon_years=horizon_years, first_cap_pct=first_cap,
                     periodic_cap_pct=periodic_cap, lifetime_cap_pct=lifetime_cap, reset_months=reset_months)
    return {**r, "value_type": "hypothetical", "note": NOTE + " The index paths are scenarios, not forecasts; check your loan's "
            "actual index, margin and caps in its disclosure."}


@router.get("/refinance")
def calc_refinance(balance: float = Query(..., gt=0), current_rate: float = Query(..., ge=0, le=25),
                   remaining_years: float = Query(..., gt=0, le=40), new_rate: float = Query(..., ge=0, le=25),
                   new_years: int = Query(30, ge=5, le=40), closing_costs: float = Query(0, ge=0),
                   horizon_years: int = Query(10, ge=1, le=40), finance_costs: bool = False):
    r = refinance(balance=balance, current_rate_pct=current_rate, remaining_years=remaining_years, new_rate_pct=new_rate,
                  new_years=new_years, closing_costs=closing_costs, horizon_years=horizon_years, finance_costs=finance_costs)
    return {**r, "value_type": "hypothetical", "note": NOTE + " Break-even compares total cost (payments plus what is still "
            "owed), so stretching the term is not counted as savings."}


@router.get("/emergency-fund")
def calc_emergency_fund(monthly_essentials: float = Query(..., gt=0), months_target: float = Query(6, gt=0, le=24),
                        current_savings: float = Query(0, ge=0), monthly_contribution: float = Query(0, ge=0),
                        savings_rate: float = Query(0, ge=0, le=20)):
    r = emergency_fund(monthly_essentials=monthly_essentials, months_target=months_target, current_savings=current_savings,
                       monthly_contribution=monthly_contribution, savings_rate_pct=savings_rate)
    return {**r, "value_type": "hypothetical", "note": NOTE}


@router.get("/savings-vs-inflation")
def calc_savings_vs_inflation(amount: float = Query(..., ge=0), monthly_contribution: float = Query(0, ge=0),
                              rate: float = Query(..., ge=0, le=25), inflation: float = Query(..., ge=-5, le=50),
                              years: int = Query(10, ge=1, le=50)):
    r = savings_vs_inflation(amount=amount, monthly_contribution=monthly_contribution, rate_pct=rate,
                             inflation_pct=inflation, years=years)
    return {**r, "value_type": "hypothetical", "note": NOTE + " 'Real' means in today's dollars at the inflation rate entered."}
