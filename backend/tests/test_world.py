"""International purchasing power: World Bank connector, panels and API, without network."""
import datetime as dt

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.connectors.base import ConnectorError
from app.connectors.worldbank import WorldBankConnector
from app.main import app
from app.models import Geography, Indicator

api = TestClient(app)
THIS_YEAR = dt.date.today().year

COUNTRIES = [
    {"id": "USA", "name": "United States", "region": {"id": "NAC", "value": "North America"}},
    {"id": "MEX", "name": "Mexico", "region": {"id": "LCN", "value": "Latin America & Caribbean "}},
    {"id": "JPN", "name": "Japan", "region": {"id": "EAS", "value": "East Asia & Pacific"}},
    {"id": "NZL", "name": "New Zealand", "region": {"id": "EAS", "value": "East Asia & Pacific"}},
    {"id": "WLD", "name": "World", "region": {"id": "NA", "value": "Aggregates"}},
] + [{"id": f"X{i:02d}", "name": f"Testland {i}", "region": {"id": "SSF", "value": "Sub-Saharan Africa "}} for i in range(150)]

# Fixture values per (indicator, country): (first year, value function of year offset)
VALUES = {
    "NY.GDP.PCAP.PP.CD": {"USA": 60000, "MEX": 20000, "JPN": 45000, "NZL": 50000, "WLD": 18000},
    "PA.NUS.PPP": {"USA": 1.0, "MEX": 11.0, "JPN": 87.5, "WLD": 1.0},
    "PA.NUS.PRVT.PP": {"USA": 1.0, "MEX": 10.0, "JPN": 100.0, "WLD": 1.0},
    "PA.NUS.FCRF": {"USA": 1.0, "MEX": 20.0, "JPN": 125.0, "WLD": 1.0},
    "FP.CPI.TOTL.ZG": {"USA": 3.0, "MEX": 4.5, "JPN": 1.0, "WLD": 5.0},
}
LAST_YEAR = THIS_YEAR - 2  # latest published year in the fixture


def handler(req: httpx.Request):
    path = req.url.path
    if path.endswith("/country"):
        return httpx.Response(200, json=[{"page": 1, "pages": 1, "total": len(COUNTRIES)}, COUNTRIES])
    code = path.split("/indicator/")[1]
    if code not in VALUES:
        return httpx.Response(200, json=[{"message": [{"id": "120", "key": "Invalid value", "value": "The provided parameter value is not valid"}]}])
    rows = []
    for iso3, base in VALUES[code].items():
        for y in range(2000, THIS_YEAR):
            v = None if y > LAST_YEAR or (iso3 == "MEX" and y == 2010) else base
            rows.append({"indicator": {"id": code, "value": code}, "country": {"id": iso3[:2], "value": iso3},
                         "countryiso3code": iso3, "date": str(y), "value": v, "unit": "", "obs_status": "", "decimal": 1})
    page = int(req.url.params.get("page", 1))
    half = len(rows) // 2  # two pages, to exercise pagination
    chunk = rows[:half] if page == 1 else rows[half:]
    return httpx.Response(200, json=[{"page": page, "pages": 2, "per_page": half, "total": len(rows), "lastupdated": "2026-12-16"}, chunk])


def connector():
    return WorldBankConnector(client=httpx.Client(transport=httpx.MockTransport(handler)))


def test_worldbank_discover_excludes_aggregates_and_maps_codes():
    c = connector()
    places = c.discover("wdi?indicator=NY.GDP.PCAP.PP.CD", "world")
    codes = {p.code for p in places}
    assert {"US", "MEX", "JPN"} <= codes and "WLD" not in codes and "USA" not in codes
    mex = next(p for p in places if p.code == "MEX")
    r = c.fetch(mex.series_id)
    years = [o.date.year for o in r.observations]
    assert years[0] == 2000 and years[-1] == LAST_YEAR  # unpublished trailing years are dropped
    assert next(o for o in r.observations if o.date.year == 2010).value is None  # a gap stays a gap
    assert r.metadata.last_updated.date() == dt.date(2026, 12, 16)


def test_worldbank_error_message_is_an_error():
    with pytest.raises(ConnectorError, match="Invalid value"):
        connector().discover("wdi?indicator=NOPE", "world")


@pytest.fixture
def loaded(db):
    from app.pipeline.panels import run_panels

    keys = ["wb_gdp_pc_ppp", "wb_ppp_gdp", "wb_ppp_private", "wb_fx_avg", "wb_inflation"]
    c = connector()
    return run_panels(db, keys=keys, connector_factory=lambda code: c)


def test_world_panels_load(db, loaded):
    assert loaded.status == "success", loaded.message
    ind = db.scalar(select(Indicator).where(Indicator.key == "wb_gdp_pc_ppp:MEX"))
    assert ind.panel_key == "wb_gdp_pc_ppp" and ind.dashboards == []
    geo = db.scalar(select(Geography).where(Geography.code == "NZL"))
    assert geo.level == "country" and geo.currency_code is None and geo.parent_code is None


def test_world_table_and_series(db, loaded):
    t = api.get("/api/v1/world/table").json()
    assert t["rows"][0]["code"] == "US"  # reference row first, then alphabetical
    names = [r["name"] for r in t["rows"][1:]]
    assert names == sorted(names, key=str.lower)
    mex = next(r for r in t["rows"] if r["code"] == "MEX")
    assert mex["latest"]["gdp_pc_ppp"] == {"value": 20000.0, "year": LAST_YEAR}
    assert mex["latest"]["consumer_price_level"]["value"] == pytest.approx(0.5)  # 10 / 20
    assert mex["dollar_100_buys"]["value"] == pytest.approx(200.0)
    assert mex["latest"]["price_level"]["value"] == pytest.approx(0.55)  # 11 / 20, derived
    us = t["rows"][0]
    assert us["latest"]["consumer_price_level"]["value"] == pytest.approx(1.0)
    s = api.get("/api/v1/world/series?metric=gdp_pc_ppp&codes=MEX,JPN").json()
    assert [x["code"] for x in s["series"]] == ["US", "JPN", "MEX"]
    assert s["series"][2]["points"][0] == ["2000-01-01", 20000.0]
    d = api.get("/api/v1/world/series?metric=consumer_price_level&codes=JPN").json()
    assert d["derived"] is True and d["series"][1]["points"][-1][1] == pytest.approx(0.8)
    g = api.get("/api/v1/world/series?metric=price_level&codes=JPN").json()
    assert g["derived"] is True and g["series"][1]["points"][-1][1] == pytest.approx(0.7)
    assert api.get("/api/v1/world/series?metric=bogus&codes=MEX").status_code == 422


def test_one_retired_indicator_does_not_block_the_others():
    c = connector()
    c.prefetch_panels([("wdi?indicator=PA.NUS.PPPC.RF", "world"), ("wdi?indicator=FP.CPI.TOTL.ZG", "world")])
    assert c.discover("wdi?indicator=FP.CPI.TOTL.ZG", "world")
    with pytest.raises(ConnectorError, match="Invalid value"):
        c.discover("wdi?indicator=PA.NUS.PPPC.RF", "world")
