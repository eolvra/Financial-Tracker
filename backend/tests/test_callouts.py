import numpy as np
import pandas as pd

from app.analytics.callouts import card_callouts, rank
from app.analytics.stats import summarize


def card(key, s, units="Percent", us="%", basis="level", freq="m"):
    return {"key": key, "name": key, "units_short": us, "available": True, "status": "current", "last_error": None,
            "summary": summarize(s, freq, units, basis=basis)}


def mseries(vals, start="2000-01-01"):
    return pd.Series(vals, index=pd.date_range(start, periods=len(vals), freq="MS"), dtype=float)


def test_record_high_and_extreme():
    s = mseries(list(np.sin(np.linspace(0, 20, 300)) * 2 + 5) + [9.0])
    out = card_callouts(card("x", s), s)
    kinds = {c["kind"] for c in out}
    assert "extreme" in kinds and "high" in kinds
    assert any("highest on record" in c["text"] for c in out)


def test_trending_series_uses_yoy_not_level():
    s = mseries([100 * 1.002 ** i for i in range(300)])  # steady 2.4%/yr growth -> level always at a high
    c = card("cpi", s, units="Index 1982-1984=100", us="Index", basis="yoy")
    assert c["summary"]["percentile_basis"] == "yoy"
    out = card_callouts(c, s)
    assert not any(o["kind"] in ("high", "extreme") for o in out)  # nothing unusual about steady inflation


def test_sign_change():
    s = mseries([0.5] * 100 + [0.3, 0.1, -0.2, -0.4])
    out = card_callouts(card("spread", s, us="pp"), s)
    assert any(o["kind"] == "sign" and "negative" in o["text"] for o in out)


def test_rank_one_per_indicator():
    cs = [{"key": "a", "score": 3}, {"key": "a", "score": 5}, {"key": "b", "score": 4}]
    r = rank(cs, 5)
    assert [(c["key"], c["score"]) for c in r] == [("a", 5), ("b", 4)]


def test_normal_reading_has_no_callout():
    rng = np.random.default_rng(0)
    s = mseries(list(5 + rng.normal(0, 0.3, 300)) + [5.0])
    assert card_callouts(card("x", s), s) == []
