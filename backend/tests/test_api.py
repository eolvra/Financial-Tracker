import datetime as dt

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import FakeConnector, daily, monthly

client = TestClient(app)


def load(db):
    from app.pipeline.ingest import run_refresh

    today = dt.date.today()
    start = (today - dt.timedelta(days=800)).isoformat()
    data = {
        "DGS10": daily(start, [4.0 + i * 0.001 for i in range(560)]),
        "DGS2": daily(start, [4.5 - i * 0.001 for i in range(560)]),
        "CPIAUCSL": monthly("2015-01-01", [230 + i * 0.5 for i in range(118)], units="Index 1982-1984=100"),
    }
    fake = FakeConnector(data)
    return run_refresh(db, keys=["ust_10y", "ust_2y", "cpi"], connector_factory=lambda c: fake)


def test_health_and_navigation(db):
    assert client.get("/api/v1/health").json()["status"] == "ok"
    nav = client.get("/api/v1/navigation").json()
    assert len(nav) == 6


def test_dashboard_shows_unavailable_and_unloaded(db):
    load(db)
    d = client.get("/api/v1/dashboards/markets").json()
    cards = {c["key"]: c for s in d["sections"] for c in s["cards"]}
    assert cards["ust_10y"]["summary"]["available"] is True
    assert cards["ust_10y"]["source"]["code"] == "fred"
    assert cards["russell_2000"]["status"] == "unavailable" and cards["russell_2000"]["unavailable_reason"]
    assert cards["sp500"]["status"] == "not_loaded"


def test_observations_transform_and_csv(db):
    load(db)
    r = client.get("/api/v1/indicators/cpi/observations", params={"transform": "yoy_pct", "start": "2020-01-01"}).json()
    assert r["value_type"] == "derived"
    assert r["points"][0][0] == "2020-01-01" and r["points"][0][1] is not None
    csv = client.get("/api/v1/indicators/cpi/observations", params={"format": "csv"})
    assert csv.status_code == 200 and "Source:" in csv.text and "date,value" in csv.text


def test_yield_curve_and_calculators(db):
    load(db)
    yc = client.get("/api/v1/markets/yield-curve").json()
    assert yc["available"] is True
    latest = yc["curves"][0]
    assert {p["tenor"]: p["value"] for p in latest["points"]}["1M"] is None  # not loaded -> null, not invented
    m = client.get("/api/v1/calculators/mortgage", params={"price": 400000, "down_payment": 100000, "rate": 6, "years": 30}).json()
    assert round(m["monthly_payment"], 2) == 1798.65 and m["value_type"] == "hypothetical"
    pp = client.get("/api/v1/calculators/purchasing-power", params={"amount": 100, "from_date": "2015-01-01", "to_date": "2020-01-01"}).json()
    assert pp["equivalent_amount"] > 100


def test_watchlist_crud(db):
    load(db)
    w = client.post("/api/v1/watchlists", json={"name": "Core"}).json()
    client.post(f"/api/v1/watchlists/{w['id']}/items", json={"asset_type": "rate", "symbol": "DGS10", "indicator_key": "ust_10y"})
    client.post(f"/api/v1/watchlists/{w['id']}/items", json={"asset_type": "stock", "symbol": "msft"})
    full = client.get(f"/api/v1/watchlists/{w['id']}").json()
    assert full["items"][0]["data"]["summary"]["available"]
    assert full["items"][1]["data"] is None and "market-data" in full["items"][1]["data_note"]


def test_quality_endpoints(db):
    load(db)
    s = client.get("/api/v1/quality/summary").json()
    assert s["last_run"]["status"] == "success"
    assert s["status_counts"]["unavailable"] >= 1
