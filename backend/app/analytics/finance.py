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


# --------------------------------------------------------------------------- Phase 5 tools
# Every function below is a hypothetical projection from the inputs it is given. None of
# them predicts rates, prices or returns; the caller supplies those as assumptions.

def _loan_balance(principal: float, annual_rate_pct: float, years: float, months_paid: int) -> float:
    """Remaining balance of a fixed-rate amortizing loan after `months_paid` payments."""
    n = int(round(years * 12))
    r = annual_rate_pct / 100 / 12
    k = min(months_paid, n)
    if r == 0:
        return max(principal * (1 - k / n), 0.0)
    pay = monthly_payment(principal, annual_rate_pct, years)
    return max(principal * (1 + r) ** k - pay * ((1 + r) ** k - 1) / r, 0.0)


def rent_vs_buy(*, price: float, down_payment: float, rate_pct: float, loan_years: int, horizon_years: int,
                rent_monthly: float, rent_growth_pct: float, home_growth_pct: float, invest_return_pct: float,
                property_tax_pct: float, insurance_annual: float, maintenance_pct: float, hoa_monthly: float = 0.0,
                closing_buy_pct: float = 3.0, closing_sell_pct: float = 6.0, renter_insurance_annual: float = 0.0) -> dict:
    """Compare the net worth of buying vs renting and investing the difference, month by month.

    Buyer: pays mortgage, property tax, insurance, maintenance and HOA; owns the home (sold at
    the end, minus selling costs). Renter: invests the down payment and buying costs on day one,
    then invests whatever the owner spends beyond the rent each month (and vice versa: if
    renting costs more, the owner invests the difference). Income-tax effects (mortgage-interest
    deduction, capital-gains exclusion) are not modelled.
    """
    if down_payment > price:
        raise ValueError("Down payment cannot exceed the price")
    if horizon_years < 1 or horizon_years > 40:
        raise ValueError("Horizon must be 1-40 years")
    loan = price - down_payment
    pay = monthly_payment(loan, rate_pct, loan_years)
    g_home = (1 + home_growth_pct / 100) ** (1 / 12) - 1
    g_rent = (1 + rent_growth_pct / 100) ** (1 / 12) - 1
    r_inv = (1 + invest_return_pct / 100) ** (1 / 12) - 1
    buy_closing = price * closing_buy_pct / 100
    renter_inv = down_payment + buy_closing
    owner_inv = 0.0
    home = price
    rent = rent_monthly
    yearly, breakeven_year = [], None
    owner_cost_total = renter_cost_total = 0.0
    first_owner_cost = None
    for m in range(1, horizon_years * 12 + 1):
        mortgage = pay if m <= loan_years * 12 else 0.0
        owner_cost = (mortgage + home * property_tax_pct / 100 / 12 + insurance_annual / 12
                      + home * maintenance_pct / 100 / 12 + hoa_monthly)
        renter_cost = rent + renter_insurance_annual / 12
        if first_owner_cost is None:
            first_owner_cost = owner_cost
        owner_cost_total += owner_cost
        renter_cost_total += renter_cost
        renter_inv *= 1 + r_inv
        owner_inv *= 1 + r_inv
        diff = owner_cost - renter_cost
        if diff > 0:
            renter_inv += diff
        else:
            owner_inv += -diff
        home *= 1 + g_home
        rent *= 1 + g_rent
        if m % 12 == 0:
            y = m // 12
            bal = _loan_balance(loan, rate_pct, loan_years, m)
            owner_nw = home * (1 - closing_sell_pct / 100) - bal + owner_inv
            yearly.append({"year": y, "home_value": home, "loan_balance": bal, "owner_net_worth": owner_nw,
                           "renter_net_worth": renter_inv, "difference": owner_nw - renter_inv})
            if breakeven_year is None and owner_nw >= renter_inv:
                breakeven_year = y
    last = yearly[-1]
    return {
        "monthly_mortgage": pay,
        "first_month_owner_cost": first_owner_cost,
        "first_month_rent": rent_monthly + renter_insurance_annual / 12,
        "buy_closing_costs": buy_closing,
        "total_owner_costs": owner_cost_total, "total_renter_costs": renter_cost_total,
        "yearly": yearly,
        "breakeven_year": breakeven_year,
        "result_at_horizon": {"owner_net_worth": last["owner_net_worth"], "renter_net_worth": last["renter_net_worth"],
                              "difference": last["difference"], "better": "buy" if last["difference"] > 0 else "rent"},
    }


def arm_schedule(*, loan: float, start_rate_pct: float, years: int, fixed_years: int, margin_pct: float,
                 index_path_pct: list[float], first_cap_pct: float = 2.0, periodic_cap_pct: float = 1.0,
                 lifetime_cap_pct: float = 5.0, reset_months: int = 6, floor_pct: float | None = None) -> list[dict]:
    """Monthly payments of an adjustable-rate mortgage under one assumed index path.

    `index_path_pct[i]` is the assumed index value at the i-th reset (the last value repeats).
    At each reset the rate moves to index + margin, limited by the first-adjustment cap, the
    periodic cap and the lifetime cap (start rate + lifetime cap). The payment is re-amortized
    over the remaining term at every reset.
    """
    n = years * 12
    floor = margin_pct if floor_pct is None else floor_pct
    rate, bal = start_rate_pct, loan
    pay = monthly_payment(loan, rate, years)
    out, reset = [], 0
    for m in range(1, n + 1):
        if m > fixed_years * 12 and (m - fixed_years * 12 - 1) % reset_months == 0:
            idx = index_path_pct[min(reset, len(index_path_pct) - 1)]
            target = idx + margin_pct
            cap = first_cap_pct if reset == 0 else periodic_cap_pct
            new = min(max(target, rate - cap, floor), rate + cap, start_rate_pct + lifetime_cap_pct)
            rate = round(new, 6)
            pay = monthly_payment(bal, rate, (n - m + 1) / 12)
            reset += 1
        interest = bal * rate / 100 / 12
        princ = min(pay - interest, bal)
        bal -= princ
        out.append({"month": m, "rate": rate, "payment": pay, "interest": interest, "balance": max(bal, 0.0)})
        if bal <= 0.005:
            break
    return out


def fixed_vs_arm(*, loan: float, fixed_rate_pct: float, arm_start_rate_pct: float, years: int, fixed_years: int,
                 margin_pct: float, index_now_pct: float, horizon_years: int, first_cap_pct: float = 2.0,
                 periodic_cap_pct: float = 1.0, lifetime_cap_pct: float = 5.0, reset_months: int = 6) -> dict:
    """Total cost over the horizon: fixed loan vs an ARM under three assumed index paths."""
    h = min(horizon_years, years) * 12
    fixed_pay = monthly_payment(loan, fixed_rate_pct, years)
    fixed_paid = fixed_pay * h
    fixed_bal = _loan_balance(loan, fixed_rate_pct, years, h)
    resets = years * 12 // reset_months + 1
    scenarios = {
        "index_falls": ("Index falls 1 point and stays", [max(index_now_pct - 1, 0)] * resets),
        "index_flat": ("Index stays where it is today", [index_now_pct] * resets),
        "index_rises": ("Index rises 1 point a year, up to +3", [index_now_pct + min(i * reset_months / 12 + 1, 3) for i in range(resets)]),
        "worst_case": ("Rate hits every cap (worst case)", [index_now_pct + 100] * resets),
    }
    out = {}
    for k, (label, path) in scenarios.items():
        sch = arm_schedule(loan=loan, start_rate_pct=arm_start_rate_pct, years=years, fixed_years=fixed_years,
                           margin_pct=margin_pct, index_path_pct=path, first_cap_pct=first_cap_pct,
                           periodic_cap_pct=periodic_cap_pct, lifetime_cap_pct=lifetime_cap_pct, reset_months=reset_months)
        within = sch[:h]
        paid = sum(x["payment"] for x in within)
        bal = within[-1]["balance"] if within else loan
        # Cost = payments made + balance still owed, minus what the fixed loan leaves owed.
        out[k] = {"label": label, "total_paid": paid, "balance_at_horizon": bal,
                  "cost_vs_fixed": (paid + bal) - (fixed_paid + fixed_bal),
                  "max_payment": max(x["payment"] for x in sch), "max_rate": max(x["rate"] for x in sch),
                  "payment_after_first_reset": next((x["payment"] for x in sch if x["month"] == fixed_years * 12 + 1), None),
                  "yearly_payment": [round(sch[min(i * 12, len(sch) - 1)]["payment"], 2) for i in range(min(horizon_years, years))]}
    return {"fixed": {"monthly_payment": fixed_pay, "total_paid": fixed_paid, "balance_at_horizon": fixed_bal},
            "arm_initial_payment": monthly_payment(loan, arm_start_rate_pct, years),
            "fully_indexed_rate_now": index_now_pct + margin_pct, "scenarios": out}


def refinance(*, balance: float, current_rate_pct: float, remaining_years: float, new_rate_pct: float,
              new_years: int, closing_costs: float, horizon_years: int, finance_costs: bool = False) -> dict:
    """Refinance break-even: when the cumulative savings cover the closing costs.

    Compares total cost (payments made + balance still owed) month by month, so a longer new
    term does not look like savings just because the payment is lower.
    """
    new_principal = balance + (closing_costs if finance_costs else 0.0)
    old_pay = monthly_payment(balance, current_rate_pct, remaining_years)
    new_pay = monthly_payment(new_principal, new_rate_pct, new_years)
    upfront = 0.0 if finance_costs else closing_costs
    old_n = int(round(remaining_years * 12))
    breakeven_month, simple_breakeven = None, None
    if old_pay > new_pay:
        simple_breakeven = closing_costs / (old_pay - new_pay)
    old_paid = new_paid = 0.0
    yearly = []
    for m in range(1, horizon_years * 12 + 1):
        old_paid += old_pay if m <= old_n else 0.0
        new_paid += new_pay if m <= new_years * 12 else 0.0
        old_total = old_paid + _loan_balance(balance, current_rate_pct, remaining_years, m)
        new_total = upfront + new_paid + _loan_balance(new_principal, new_rate_pct, new_years, m)
        if breakeven_month is None and new_total <= old_total:
            breakeven_month = m
        if m % 12 == 0:
            yearly.append({"year": m // 12, "keep_total_cost": old_total, "refi_total_cost": new_total,
                           "savings": old_total - new_total})
    lifetime_old = old_pay * old_n
    lifetime_new = new_pay * new_years * 12 + upfront
    return {"old_payment": old_pay, "new_payment": new_pay, "monthly_change": new_pay - old_pay,
            "simple_breakeven_months": simple_breakeven, "breakeven_month": breakeven_month,
            "lifetime_cost_keep": lifetime_old, "lifetime_cost_refi": lifetime_new,
            "lifetime_difference": lifetime_old - lifetime_new, "yearly": yearly}


def emergency_fund(*, monthly_essentials: float, months_target: float, current_savings: float,
                   monthly_contribution: float, savings_rate_pct: float) -> dict:
    target = monthly_essentials * months_target
    gap = max(target - current_savings, 0.0)
    r = savings_rate_pct / 100 / 12
    bal, months = current_savings, 0
    while bal < target and months < 600:
        months += 1
        bal = bal * (1 + r) + monthly_contribution
        if monthly_contribution <= 0 and r == 0:
            break
    reached = bal >= target
    return {"target": target, "gap": gap, "months_covered_now": current_savings / monthly_essentials if monthly_essentials else None,
            "months_to_target": months if reached else None, "reachable": reached}


def savings_vs_inflation(*, amount: float, monthly_contribution: float, rate_pct: float, inflation_pct: float, years: int) -> dict:
    r = rate_pct / 100 / 12
    i = (1 + inflation_pct / 100) ** (1 / 12) - 1
    bal, contributed, yearly = amount, amount, []
    for m in range(1, years * 12 + 1):
        bal = bal * (1 + r) + monthly_contribution
        contributed += monthly_contribution
        if m % 12 == 0:
            deflator = (1 + i) ** m
            yearly.append({"year": m // 12, "nominal": bal, "real": bal / deflator, "contributed": contributed,
                           "contributed_real": None})
    real_rate = ((1 + rate_pct / 100) / (1 + inflation_pct / 100) - 1) * 100
    last = yearly[-1] if yearly else {"nominal": amount, "real": amount}
    return {"nominal_end": last["nominal"], "real_end": last["real"], "contributed": contributed,
            "real_rate_pct": real_rate, "yearly": yearly}
