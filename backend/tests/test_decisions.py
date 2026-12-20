"""Personal decision tools (Phase 5): calculation engine and /calculators endpoints.

Observations used here are TEST FIXTURES, never written to the real database.
"""
import datetime as dt

import pytest
from fastapi.testclient import TestClient

from app.analytics.finance import (_loan_balance, arm_schedule, emergency_fund, fixed_vs_arm, monthly_payment, refinance,
                                   rent_vs_buy, savings_vs_inflation)
from app.main import app
from tests.conftest import FakeConnector, daily, monthly

client = TestClient(app)


def test_loan_balance_matches_amortization():
    assert _loan_balance(300000, 6, 30, 0) == pytest.approx(300000)
    assert _loan_balance(300000, 6, 30, 360) == pytest.approx(0, abs=0.01)
    # Known value: $300k at 6% for 30 years has about $251.4k left after 10 years.
    assert _loan_balance(300000, 6, 30, 120) == pytest.approx(251057, abs=50)
    assert _loan_balance(120000, 0, 10, 60) == pytest.approx(60000)


def base_rvb(**kw):
    args = dict(price=400000, down_payment=80000, rate_pct=6.5, loan_years=30, horizon_years=10, rent_monthly=2200,
                rent_growth_pct=3, home_growth_pct=3, invest_return_pct=5, property_tax_pct=1.1, insurance_annual=1800,
                maintenance_pct=1, hoa_monthly=0, closing_buy_pct=3, closing_sell_pct=6)
    args.update(kw)
    return rent_vs_buy(**args)


def test_rent_vs_buy_structure_and_direction():
    r = base_rvb()
    assert len(r["yearly"]) == 10 and r["monthly_mortgage"] == pytest.approx(monthly_payment(320000, 6.5, 30))
    assert r["first_month_owner_cost"] > r["monthly_mortgage"]
    # Faster home-price growth must favour buying; cheaper rent must favour renting.
    assert base_rvb(home_growth_pct=6)["result_at_horizon"]["difference"] > r["result_at_horizon"]["difference"]
    assert base_rvb(rent_monthly=1500)["result_at_horizon"]["difference"] < r["result_at_horizon"]["difference"]
    hot = base_rvb(home_growth_pct=8, horizon_years=15)
    assert hot["breakeven_year"] is not None and hot["result_at_horizon"]["better"] == "buy"
    with pytest.raises(ValueError):
        base_rvb(down_payment=500000)


def test_arm_caps_are_respected():
    sch = arm_schedule(loan=300000, start_rate_pct=5.5, years=30, fixed_years=5, margin_pct=2.75,
                       index_path_pct=[50.0], first_cap_pct=2, periodic_cap_pct=1, lifetime_cap_pct=5)
    rates = [x["rate"] for x in sch]
    assert all(r == 5.5 for r in rates[:60])
    assert rates[60] == pytest.approx(7.5)        # first cap +2
    assert rates[66] == pytest.approx(8.5)        # periodic cap +1
    assert max(rates) == pytest.approx(10.5)      # lifetime cap start + 5
    assert sch[-1]["balance"] == pytest.approx(0, abs=0.5)


def test_fixed_vs_arm_scenarios_order():
    r = fixed_vs_arm(loan=300000, fixed_rate_pct=6.5, arm_start_rate_pct=5.75, years=30, fixed_years=5, margin_pct=2.75,
                     index_now_pct=4.0, horizon_years=10)
    s = r["scenarios"]
    assert set(s) == {"index_falls", "index_flat", "index_rises", "worst_case"}
    costs = [s[k]["cost_vs_fixed"] for k in ("index_falls", "index_flat", "index_rises", "worst_case")]
    assert costs == sorted(costs)
    assert s["worst_case"]["max_rate"] == pytest.approx(10.75)
    assert r["fully_indexed_rate_now"] == pytest.approx(6.75)
    assert len(s["index_flat"]["yearly_payment"]) == 10


def test_refinance_breakeven():
    r = refinance(balance=300000, current_rate_pct=7.5, remaining_years=28, new_rate_pct=6.25, new_years=30,
                  closing_costs=6000, horizon_years=10)
    assert r["monthly_change"] < 0
    assert r["simple_breakeven_months"] == pytest.approx(6000 / -r["monthly_change"])
    assert r["breakeven_month"] is not None and r["breakeven_month"] < 60
    # A refinance to a higher rate never breaks even.
    worse = refinance(balance=300000, current_rate_pct=5, remaining_years=28, new_rate_pct=6, new_years=28,
                      closing_costs=3000, horizon_years=10)
    assert worse["breakeven_month"] is None and worse["simple_breakeven_months"] is None


def test_emergency_fund_and_savings_vs_inflation():
    e = emergency_fund(monthly_essentials=4000, months_target=6, current_savings=6000, monthly_contribution=500,
                       savings_rate_pct=0)
    assert e["target"] == 24000 and e["gap"] == 18000 and e["months_to_target"] == 36 and e["months_covered_now"] == 1.5
    stuck = emergency_fund(monthly_essentials=4000, months_target=6, current_savings=0, monthly_contribution=0,
                           savings_rate_pct=0)
    assert stuck["reachable"] is False and stuck["months_to_target"] is None
    s = savings_vs_inflation(amount=10000, monthly_contribution=0, rate_pct=0, inflation_pct=3, years=10)
    assert s["nominal_end"] == pytest.approx(10000)
    assert s["real_end"] == pytest.approx(10000 / 1.03 ** 10, rel=1e-6)
    assert s["real_rate_pct"] == pytest.approx(-2.9126, abs=1e-3)


def load(db):
    from app.pipeline.ingest import run_refresh

    today = dt.date.today()
    start_d = (today - dt.timedelta(days=60)).isoformat()
    months = 12 * 11 + 1
    m0 = dt.date(today.year - 11, today.month, 1).isoformat()
    data = {
        "MORTGAGE30US": daily(start_d, [6.2] * 20),
        "SOFR30DAYAVG": daily(start_d, [4.3] * 20),
        "CPIAUCSL": monthly(m0, [100 * 1.03 ** (i / 12) for i in range(months)], units="Index 1982-1984=100"),
        "CSUSHPINSA": monthly(m0, [200 * 1.05 ** (i / 12) for i in range(months)], units="Index Jan 2000=100"),
    }
    fake = FakeConnector(data)
    return run_refresh(db, keys=["mortgage_30y", "sofr_30d", "cpi", "case_shiller_national"], connector_factory=lambda c: fake)


def test_defaults_come_from_loaded_data_only(db):
    load(db)
    d = client.get("/api/v1/calculators/defaults").json()["defaults"]
    assert d["mortgage_30y"]["value"] == 6.2 and d["mortgage_30y"]["as_of"]
    assert d["sofr_30d"]["value"] == 4.3
    assert d["cpi_yoy"]["value"] == pytest.approx(3.0, abs=0.01)
    assert d["home_growth_10y"]["value"] == pytest.approx(5.0, abs=0.01) and d["home_growth_10y"]["kind"] == "history"
    # Not loaded -> left out, never invented.
    assert "mortgage_15y" not in d and "deposit_rate_savings" not in d and "rent_growth_10y" not in d


def test_calculator_endpoints(db):
    p = {"price": 400000, "down_payment": 80000, "rate": 6.5, "rent_monthly": 2200}
    r = client.get("/api/v1/calculators/rent-vs-buy", params=p).json()
    assert r["value_type"] == "hypothetical" and len(r["yearly"]) == 10 and "Not financial advice" in r["note"]
    assert client.get("/api/v1/calculators/rent-vs-buy", params={**p, "down_payment": 500000}).status_code == 400
    a = client.get("/api/v1/calculators/fixed-vs-arm", params={"loan": 300000, "fixed_rate": 6.5, "arm_rate": 5.75,
                                                              "index_now": 4}).json()
    assert "worst_case" in a["scenarios"]
    f = client.get("/api/v1/calculators/refinance", params={"balance": 300000, "current_rate": 7.5, "remaining_years": 28,
                                                           "new_rate": 6.25, "closing_costs": 6000}).json()
    assert f["breakeven_month"] is not None
    e = client.get("/api/v1/calculators/emergency-fund", params={"monthly_essentials": 4000, "current_savings": 6000,
                                                                "monthly_contribution": 500}).json()
    assert e["months_to_target"] == 36
    s = client.get("/api/v1/calculators/savings-vs-inflation", params={"amount": 10000, "rate": 0.4, "inflation": 3}).json()
    assert s["real_end"] < 10000 and len(s["yearly"]) == 10
    assert client.get("/api/v1/calculators/savings-vs-inflation", params={"amount": 1, "rate": 99, "inflation": 3}).status_code == 422
