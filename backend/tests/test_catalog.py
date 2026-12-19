from app.catalog import load_dashboards, load_indicators, validate_catalog


def test_catalog_is_consistent():
    assert validate_catalog() == []


def test_six_dashboards():
    slugs = [d["slug"] for d in load_dashboards()["dashboards"]]
    assert slugs == ["markets", "currency", "inflation", "housing", "economy", "decisions"]


def test_first_milestone_series_present():
    inds = load_indicators()
    expected = {"sp500": "SP500", "fed_funds_effective": "DFF", "ust_10y": "DGS10", "ust_2y": "DGS2",
                "cpi": "CPIAUCSL", "unemployment_rate": "UNRATE", "real_gdp_growth": "A191RL1Q225SBEA",
                "mortgage_30y": "MORTGAGE30US"}
    for key, sid in expected.items():
        assert inds[key].series_id == sid
        assert inds[key].available


def test_unavailable_items_explain_why():
    for d in load_indicators().values():
        if not d.available:
            assert d.unavailable_reason, d.key


def test_countries_treated_equally():
    # Every comparison currency is a plain FX indicator on the currency dashboard; no country gets special sections.
    fx = [d for d in load_indicators().values() if d.category == "fx"]
    assert len(fx) == 10
    assert all(d.dashboards == ("currency",) for d in fx)
