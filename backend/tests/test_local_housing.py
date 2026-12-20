"""Geographic panels (states/metros): connectors, pipeline and API, without network."""
import datetime as dt

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.connectors.census_acs import CensusAcsConnector
from app.connectors.fhfa import FhfaConnector
from app.main import app
from app.models import Geography, Indicator

api = TestClient(app)
THIS_YEAR = dt.date.today().year

HDR = "hpi_type,hpi_flavor,frequency,level,place_name,place_id,yr,period,index_nsa,index_sa,rstderr,note\n"


def fhfa_csv():
    rows = []
    for y in range(THIS_YEAR - 7, THIS_YEAR):
        for q in range(1, 5):
            g = (y - 2000) * 4 + q
            rows.append(f"traditional,purchase-only,quarterly,USA or Census Division,United States,USA,{y},{q},,{200 + g}")
            rows.append(f"traditional,purchase-only,quarterly,State,California,CA,{y},{q},,{300 + 2 * g}")
            rows.append(f"traditional,purchase-only,quarterly,State,Texas,TX,{y},{q},,{250 + g * 0.5}")
            rows.append(f"traditional,purchase-only,quarterly,State,Puerto Rico,PR,{y},{q},,100")
            rows.append(f"traditional,all-transactions,quarterly,USA or Census Division,United States,USA,{y},{q},{500 + g},")
            rows.append(f"traditional,all-transactions,quarterly,MSA,Austin-Round Rock-San Marcos TX,12420,{y},{q},{400 + 3 * g},")
            rows.append(f"traditional,all-transactions,quarterly,MSA,\"New York-Jersey City-White Plains, NY-NJ (MSAD)\",35614,{y},{q},{600 + g},")
    return HDR + "\n".join(rows) + "\n"


def acs_handler(req: httpx.Request):
    year = int(req.url.path.split("/")[2])
    if year == 2020 or year >= THIS_YEAR - 1:  # 2020 never released; latest not out yet
        return httpx.Response(404, text="unknown")
    fr = req.url.params["for"]
    vars_ = req.url.params["get"].split(",")[1:]
    k = year - 2005

    def vals(base):
        return [str(int(base * (1 + 0.03 * k) * (1 + 0.1 * i))) for i, _ in enumerate(vars_)]
    if fr == "us:1":
        return httpx.Response(200, json=[["NAME", *vars_, "us"], ["United States", *vals(1000), "1"]])
    if fr == "state:*":
        return httpx.Response(200, json=[["NAME", *vars_, "state"], ["California", *vals(2000), "06"],
                                         ["Texas", *vals(1200), "48"], ["Puerto Rico", *vals(500), "72"]])
    geo = "metropolitan statistical area/micropolitan statistical area"
    if fr == "metropolitan division:*":
        hdr = ["NAME", *vars_, geo, "metropolitan division"]
        if req.url.params["in"] == f"{geo}:*":
            if year >= 2015:  # like the live API: recent years refuse a wildcard parent
                return httpx.Response(400, text="error: wildcard not allowed for '" + geo + "' in geography hierarchy")
            return httpx.Response(200, json=[hdr, ["Old Division, NY Metro Division; New York, NY Metro Area", *vals(2000), "35620", "35644"]])
        if req.url.params["in"] != f"{geo}:35620":
            return httpx.Response(204)
        return httpx.Response(200, json=[hdr, ["New York-Jersey City-White Plains, NY-NJ Metro Division; New York-Newark-Jersey City, NY-NJ Metro Area",
                                               *vals(2500), "35620", "35614"]])
    return httpx.Response(200, json=[["NAME", *vars_, geo],
                                     ["Austin-Round Rock-San Marcos, TX Metro Area", *vals(1500), "12420"],
                                     ["New York-Newark-Jersey City, NY-NJ Metro Area", *vals(2400), "35620"],
                                     ["Zapata, TX Micro Area", *vals(300), "49820"],
                                     ["Odd, XX Metro Area", *["-666666666"] * len(vars_), "99999"]])


def test_fhfa_discover_maps_states_and_metros():
    c = FhfaConnector(client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=fhfa_csv()))))
    states = c.discover("hpi_type=traditional&hpi_flavor=purchase-only&frequency=quarterly&level=State&index=index_sa", "state")
    assert [p.code for p in states] == ["US-CA", "US-TX"]  # Puerto Rico is not a state
    metros = c.discover("hpi_type=traditional&hpi_flavor=all-transactions&frequency=quarterly&level=MSA&index=index_nsa", "metro")
    assert {(p.code, p.level, p.parent) for p in metros} == {("MSA-12420", "metro", None), ("MSA-35614", "metro_division", "MSA-35620")}
    r = c.fetch(states[0].series_id)
    assert r.observations[-1].value == 300 + 2 * ((THIS_YEAR - 1 - 2000) * 4 + 4)


def test_acs_batches_years_skips_unreleased_and_micro_areas():
    seen = []

    def handler(req):
        seen.append(req.url.params["for"])
        return acs_handler(req)
    c = CensusAcsConnector(api_key="k", client=httpx.Client(transport=httpx.MockTransport(handler)))
    c.prefetch_panels([("acs1?var=B25077_001E", "metro"), ("acs1?var=B25064_001E", "metro")])
    n_years = THIS_YEAR - 2005
    assert len(seen) == n_years  # one call per year for both variables
    places = c.discover("acs1?var=B25077_001E", "metro")
    assert [p.code for p in places] == ["MSA-12420", "MSA-35620", "MSA-99999"]  # micro area dropped
    r = c.fetch(places[0].series_id)
    assert dt.date(2020, 1, 1) not in {o.date for o in r.observations}  # a gap, never filled in
    assert "2020" in r.metadata.notes
    odd = c.fetch(places[2].series_id)
    assert all(o.value is None for o in odd.observations)  # Census sentinel = not available


def test_acs_network_errors_are_not_treated_as_missing_years():
    c = CensusAcsConnector(api_key="k", client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(503))))
    from app.connectors.base import ConnectorError
    c.prefetch_panels([("acs1?var=B25077_001E", "state")])  # the error is kept for that level...
    with pytest.raises(ConnectorError, match="after retries"):
        c.discover("acs1?var=B25077_001E", "state")  # ...and reported by its panels


@pytest.fixture
def loaded(db):
    from app.pipeline.panels import run_panels

    fhfa = FhfaConnector(client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=fhfa_csv()))))
    acs = CensusAcsConnector(api_key="k", client=httpx.Client(transport=httpx.MockTransport(acs_handler)))
    from app.catalog import load_panels
    keys = [k for k, p in load_panels().items() if p.source in ("fhfa", "census_acs")]
    run = run_panels(db, keys=keys, connector_factory=lambda code: {"fhfa": fhfa, "census_acs": acs}[code])
    return run


def test_run_panels_creates_place_indicators_outside_national_lists(db, loaded):
    assert loaded.status == "success", loaded.message
    ca = db.scalar(select(Indicator).where(Indicator.key == "hpi_state:US-CA"))
    assert ca and ca.panel_key == "hpi_state" and ca.dashboards == [] and ca.last_observation_date
    assert db.scalar(select(Geography).where(Geography.code == "MSA-35614")).level == "metro_division"
    national = api.get("/api/v1/quality/summary").json()
    assert not any(":" in i["key"] for i in national["indicators"])
    local = api.get("/api/v1/quality/summary?local=true").json()
    assert local["indicators"] and all(":" in i["key"] for i in local["indicators"])
    # the national refresh ignores panel indicators
    from app.pipeline.ingest import select_indicators
    assert not any(i.panel_key for i in select_indicators(db, None, False))


def test_location_api(db, loaded):
    states = api.get("/api/v1/locations?level=state").json()
    assert [s["code"] for s in states] == ["US-CA", "US-TX"]
    ca = api.get("/api/v1/locations/US-CA").json()
    assert set(ca["metrics"]) == {"hpi", "home_value", "rent", "income"}
    assert ca["metrics"]["hpi"]["us"]["key"] == "hpi_us_q:US"
    assert ca["metrics"]["hpi"]["change_1y_pct"] > ca["metrics"]["hpi"]["us"]["change_1y_pct"]
    d = ca["derived"]["price_to_income"]
    assert d["derived"] is True and d["latest"] == pytest.approx(1.2, rel=1e-3)  # home value is 1.2x income in the fixture
    metro = api.get("/api/v1/locations/MSA-12420").json()
    assert metro["metrics"]["hpi_at"]["us"]["key"] == "hpi_us_at:US"
    rk = api.get("/api/v1/locations/rankings?metric=hpi&level=state").json()
    assert [r["code"] for r in rk["rows"]] == ["US-CA", "US-TX"] and rk["us"]["change_1y_pct"] is not None
    assert api.get("/api/v1/locations/US").status_code == 404


def test_acs_divisions_link_to_their_metro_and_fail_on_their_own():
    c = CensusAcsConnector(api_key="k", client=httpx.Client(transport=httpx.MockTransport(acs_handler)))
    c.prefetch_panels([("acs1?var=B25077_001E", "division")])
    [d] = c.discover("acs1?var=B25077_001E", "division")
    assert (d.code, d.level, d.parent, d.name) == ("MSA-35614", "metro_division", "MSA-35620", "New York-Jersey City-White Plains, NY-NJ")
    obs = c.fetch(d.series_id).observations
    assert min(o.date.year for o in obs) == 2015  # recent years came from the per-metro queries

    def broken(req):
        if req.url.params["for"].startswith("metropolitan division"):
            return httpx.Response(503)
        return acs_handler(req)
    c2 = CensusAcsConnector(api_key="k", client=httpx.Client(transport=httpx.MockTransport(broken)))
    c2.prefetch_panels([("acs1?var=B25077_001E", "state"), ("acs1?var=B25077_001E", "division")])
    assert c2.discover("acs1?var=B25077_001E", "state")  # other levels unaffected
    from app.connectors.base import ConnectorError
    with pytest.raises(ConnectorError):
        c2.discover("acs1?var=B25077_001E", "division")


def test_metro_divisions_in_location_api(db, loaded):
    metros = api.get("/api/v1/locations?level=metro").json()
    codes = [m["code"] for m in metros]
    assert codes.index("MSA-35614") == codes.index("MSA-35620") + 1  # division listed under its metro
    div = next(m for m in metros if m["code"] == "MSA-35614")
    assert div["parent"] == "MSA-35620" and div["parent_name"].startswith("New York-Newark")
    assert next(m for m in metros if m["code"] == "MSA-35620")["divisions"] == ["MSA-35614"]
    ny = api.get("/api/v1/locations/MSA-35620").json()
    assert "hpi_at" not in ny["metrics"] and ny["divisions"][0]["code"] == "MSA-35614"
    d = api.get("/api/v1/locations/MSA-35614").json()
    assert d["parent"]["code"] == "MSA-35620" and {"hpi_at", "home_value", "income"} <= set(d["metrics"])
    assert "(MSAD)" not in d["name"]


def test_places_the_source_drops_are_hidden_not_deleted(db, loaded):
    from app.pipeline.panels import run_panels

    csv = "\n".join(l for l in fhfa_csv().splitlines() if "Austin" not in l) + "\n"
    fhfa = FhfaConnector(client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, text=csv))))
    run_panels(db, keys=["hpi_metro"], connector_factory=lambda code: fhfa)
    gone = db.scalar(select(Indicator).where(Indicator.key == "hpi_metro:MSA-12420"))
    assert gone.catalog_available is False and gone.last_observation_date  # history kept
    austin = api.get("/api/v1/locations/MSA-12420").json()
    assert "hpi_at" not in austin["metrics"] and "home_value" in austin["metrics"]
