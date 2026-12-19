import datetime as dt

import numpy as np
import pandas as pd
import pytest

from app.analytics.cycles import compare_cycles
from app.analytics.finance import amortization_summary, monthly_payment, purchasing_power
from app.analytics.recession import claims_signal, curve_signal, sahm_signal
from app.analytics.stats import classify_percentile, percentile_rank, summarize
from app.analytics.transforms import apply_transform
from app.models import QualityStatus
from app.pipeline.status import compute_status


def mseries(values, start="2020-01-01"):
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="MS"), dtype=float)


def test_yoy_uses_dates_not_positions():
    s = mseries(np.arange(100, 125, dtype=float))
    s = s.drop(s.index[5])  # a missing month must not shift the comparison
    yoy = apply_transform(s, "yoy_pct", "m")
    assert yoy[pd.Timestamp("2021-07-01")] == pytest.approx((118 / 106 - 1) * 100)
    assert np.isnan(yoy[pd.Timestamp("2021-06-01")]) if pd.Timestamp("2021-06-01") in yoy.index else True
    # Jun 2021 compares to the missing Jun 2020 -> NaN, never interpolated
    assert np.isnan(yoy[pd.Timestamp("2021-06-01")])


def test_daily_yoy_tolerates_weekends():
    idx = pd.bdate_range("2022-01-03", "2023-01-10")
    s = pd.Series(np.linspace(1, 2, len(idx)), index=idx)
    yoy = apply_transform(s, "yoy_diff", "d").dropna()
    assert len(yoy) > 0


def test_period_and_annualized():
    s = mseries([100, 101])
    assert apply_transform(s, "period_pct", "m").iloc[-1] == pytest.approx(1.0)
    assert apply_transform(s, "annualized_pct", "m").iloc[-1] == pytest.approx((1.01 ** 12 - 1) * 100)


def test_percentiles():
    v = pd.Series(np.arange(1, 101, dtype=float))
    assert percentile_rank(v, 50.0) == pytest.approx(49.5)
    assert classify_percentile(95) == "very high" and classify_percentile(50) == "normal" and classify_percentile(5) == "very low"


def test_summary_rate_changes_in_points():
    s = mseries(list(np.linspace(1, 5, 30)))
    out = summarize(s, "m", "Percent")
    assert out["change_basis"] == "percentage points"
    assert out["changes"]["1y"]["pct"] is None
    assert out["changes"]["1y"]["abs"] == pytest.approx(s.iloc[-1] - s.iloc[-13])
    assert out["history"]["full"]["percentile"] > 95
    assert "three months" in out["interpretation"]


def test_mortgage_payment_known_value():
    assert monthly_payment(300_000, 6.0, 30) == pytest.approx(1798.65, abs=0.01)
    assert monthly_payment(120_000, 0, 10) == pytest.approx(1000)
    am = amortization_summary(300_000, 6.0, 30)
    assert am["months_to_payoff"] == 360
    assert am["total_interest"] == pytest.approx(1798.65 * 360 - 300_000, rel=1e-4)
    faster = amortization_summary(300_000, 6.0, 30, extra_monthly=200)
    assert faster["months_to_payoff"] < 360 and faster["total_interest"] < am["total_interest"]


def test_purchasing_power():
    cpi = mseries([100.0] * 12 + [110.0] * 12)
    r = purchasing_power(100, cpi, "2020-03-15", "2021-03-01")
    assert r["equivalent_amount"] == pytest.approx(110)
    assert r["purchasing_power_change_pct"] == pytest.approx((1 / 1.1 - 1) * 100)
    with pytest.raises(ValueError):
        purchasing_power(100, cpi, "1990-01-01", "2021-01-01")


def test_status_freshness():
    now = dt.datetime(2024, 12, 1, tzinfo=dt.UTC)
    kw = dict(catalog_available=True, last_successful_update=now, last_revision_at=None, last_error=None, is_model_estimate=False, now=now)
    assert compute_status(frequency="Monthly", last_observation_date=dt.date(2024, 10, 1), **kw)[0] == QualityStatus.current
    assert compute_status(frequency="Monthly", last_observation_date=dt.date(2024, 8, 1), **kw)[0] == QualityStatus.delayed
    assert compute_status(frequency="Monthly", last_observation_date=dt.date(2024, 5, 1), **kw)[0] == QualityStatus.stale
    assert compute_status(frequency="Daily", last_observation_date=dt.date(2024, 11, 29), **kw)[0] == QualityStatus.current
    assert compute_status(frequency="Monthly", last_observation_date=None, **kw)[0] == QualityStatus.not_loaded
    assert compute_status(frequency="Monthly", last_observation_date=dt.date(2024, 10, 1), **{**kw, "is_model_estimate": True})[0] == QualityStatus.estimated


def test_recession_signals():
    assert sahm_signal(mseries([0.1, 0.6]))["level"] == "warning"
    assert sahm_signal(mseries([0.1, 0.2]))["level"] == "normal"
    idx = pd.bdate_range("2023-01-02", periods=500)
    inv = pd.Series([-0.5] * 400 + [0.3] * 100, index=idx)
    assert curve_signal(inv, "x", "x")["state"] == "re-steepened after inversion"
    assert curve_signal(pd.Series([-0.2] * 10, index=idx[:10]), "x", "x")["state"] == "inverted"
    claims = pd.Series([200_000.0] * 60 + [260_000.0] * 4, index=pd.date_range("2023-01-07", periods=64, freq="W-SAT"))
    assert claims_signal(claims)["level"] == "warning"


def test_cycle_alignment():
    s = mseries([float(i) for i in range(1, 200)], start="2000-01-01")
    out = compare_cycles(s, ["rec_2007"], units="Index")
    rec = out["series"][0]
    month0 = dict((m, v) for m, v in rec["points"])[0]
    assert month0 == pytest.approx(100.0)
    assert out["series"][-1]["id"] == "latest"


def test_scale_growth_does_not_create_outliers_or_sharp_moves():
    """A series that grew 20x over decades: ordinary % moves today are not flagged."""
    import numpy as np
    import pandas as pd
    from app.analytics.callouts import card_callouts
    from app.analytics.stats import summarize
    from app.pipeline.validate import find_outliers

    idx = pd.date_range("1980-01-01", periods=540, freq="MS")
    t = np.arange(len(idx))
    s = pd.Series(10 * np.exp(0.0056 * t + 0.03 * np.sin(t / 2.0)), index=idx)  # ~20x growth, steady % swings
    assert find_outliers(s, "Index 1982=100") == []
    summ = summarize(s, "m", "Index 1982=100", "level")
    assert summ["trend_3m"]["move_basis"] == "percent"
    card = {"key": "k", "name": "K", "units_short": "Index", "summary": summ, "status": "current"}
    assert not [c for c in card_callouts(card, s) if c["kind"] == "move"]
    # A genuine 30% drop in 3 months is still called out, with the percent shown.
    s2 = s.copy()
    s2.iloc[-3:] = s.iloc[-4] * np.array([0.85, 0.75, 0.70])
    card2 = {**card, "summary": summarize(s2, "m", "Index 1982=100", "level")}
    moves = [c for c in card_callouts(card2, s2) if c["kind"] == "move"]
    assert moves and "%" in moves[0]["text"] and "last 10 years" in moves[0]["text"]
