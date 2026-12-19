"""Personal-finance calculations. Outputs are hypothetical calculations, not advice."""
from __future__ import annotations

import pandas as pd


def monthly_payment(principal: float, annual_rate_pct: float, years: int) -> float:
    """Standard fixed-rate amortizing payment (principal and interest only)."""
    if principal <= 0:
        return 0.0
    n = int(round(years * 12))
    if n <= 0:
        raise ValueError("Loan term must be positive")
    r = annual_rate_pct / 100 / 12
    if r == 0:
        return principal / n
    return principal * r / (1 - (1 + r) ** -n)


def amortization_summary(principal: float, annual_rate_pct: float, years: int, extra_monthly: float = 0.0) -> dict:
    pay = monthly_payment(principal, annual_rate_pct, years)
    r = annual_rate_pct / 100 / 12
    bal, month, total_interest = principal, 0, 0.0
    yearly = []
    year_interest = year_principal = 0.0
    while bal > 0.005 and month < years * 12 + 1:
        month += 1
        interest = bal * r
        princ = min(pay + extra_monthly - interest, bal)
        bal -= princ
        total_interest += interest
        year_interest += interest
        year_principal += princ
        if month % 12 == 0 or bal <= 0.005:
            yearly.append({"year": (month - 1) // 12 + 1, "interest": year_interest, "principal": year_principal, "balance": max(bal, 0.0)})
            year_interest = year_principal = 0.0
    return {
        "monthly_payment": pay,
        "monthly_payment_with_extra": pay + extra_monthly,
        "months_to_payoff": month,
        "total_interest": total_interest,
        "total_paid": principal + total_interest,
        "yearly": yearly,
    }


def purchasing_power(amount: float, cpi: pd.Series, from_date: str, to_date: str) -> dict:
    """What `amount` dollars at from_date are equivalent to at to_date, using a price index.

    Uses the monthly index value for each month (no interpolation). If a month is not
    available, the nearest *earlier* published month is used and reported.
    """
    x = cpi.dropna()
    if x.empty:
        raise ValueError("Price index has no data")

    def pick(d: str) -> tuple[pd.Timestamp, float]:
        ts = pd.Timestamp(d).to_period("M").to_timestamp()
        cand = x[x.index <= ts]
        if cand.empty:
            raise ValueError(f"No index data on or before {d} (data starts {x.index[0].date()})")
        return cand.index[-1], float(cand.iloc[-1])

    d0, i0 = pick(from_date)
    d1, i1 = pick(to_date)
    ratio = i1 / i0
    return {
        "amount": amount,
        "from_month": d0.date().isoformat(),
        "to_month": d1.date().isoformat(),
        "index_from": i0,
        "index_to": i1,
        "equivalent_amount": amount * ratio,
        "cumulative_price_change_pct": (ratio - 1) * 100,
        "purchasing_power_change_pct": (1 / ratio - 1) * 100,
        "annualized_inflation_pct": ((ratio ** (12 / max((d1.year - d0.year) * 12 + d1.month - d0.month, 1))) - 1) * 100
        if d1 != d0
        else 0.0,
    }
