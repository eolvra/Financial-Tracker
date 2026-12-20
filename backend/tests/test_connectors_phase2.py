"""Phase 2 connectors against recorded-shape responses (no network)."""
import datetime as dt
import json

import httpx
import pytest

from app.connectors.base import ConnectorError, ConnectorNotConfigured
from app.connectors.bea import BeaConnector
from app.connectors.bls import BlsConnector, period_date
from app.connectors.census import CensusConnector
from app.connectors.fhfa import FhfaConnector
from app.connectors.treasury import TreasuryConnector


def client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


# ---------------------------------------------------------------- BLS
def test_bls_batches_parses_and_skips_annual_averages():
    calls = []

    def handler(req):
        body = json.loads(req.content)
        calls.append(body)
        series = []
        for sid in body["seriesid"]:
            data = [
                {"year": "2026", "period": "M13", "value": "999", "footnotes": [{}]},
                {"year": "2026", "period": "M11", "value": "905.1", "latest": "true", "footnotes": [{"code": "P", "text": "Preliminary."}]},
                {"year": "2026", "period": "M10", "value": "-", "footnotes": [{}]},
                {"year": "2026", "period": "M09", "value": "1,001.5", "footnotes": [{}]},
            ] if body["startyear"] >= "2007" else []
            series.append({"seriesID": sid, "catalog": {"series_title": f"T {sid}", "seasonality": "Seasonally Adjusted"}, "data": data})
        return httpx.Response(200, json={"status": "REQUEST_SUCCEEDED", "message": [], "Results": {"series": series}})

    c = BlsConnector(api_key="k", client=client(handler))
    c.prefetch([("A", None), ("B", dt.date(2026, 10, 1))])
    a = c.fetch("A")
    assert [(o.date, o.value) for o in a.observations] == [
        (dt.date(2026, 9, 1), 1001.5), (dt.date(2026, 10, 1), None), (dt.date(2026, 11, 1), 905.1)]
    assert a.window_start is None and "preliminary" in a.metadata.notes.lower()
    b = c.fetch("B")
    assert b.window_start is not None  # incremental: older stored dates are not "missing"
    assert all(len(q["seriesid"]) <= 50 for q in calls)
    assert all("registrationkey" in q for q in calls)


def test_bls_unknown_series_reports_message():
    def handler(req):
        return httpx.Response(200, json={"status": "REQUEST_SUCCEEDED",
                                         "message": ["Series does not exist for Series XYZ"],
                                         "Results": {"series": [{"seriesID": "XYZ", "data": []}]}})
    c = BlsConnector(api_key="k", client=client(handler))
    with pytest.raises(ConnectorError, match="does not exist"):
        c.fetch("XYZ")


def test_bls_period_mapping():
    assert period_date("2024", "Q03") == (dt.date(2024, 7, 1), "q")
    assert period_date("2024", "M13") is None


# ---------------------------------------------------------------- Treasury
def test_treasury_spec_filters_scale_and_pages():
    seen = []

    def handler(req):
        seen.append(dict(req.url.params))
        page = int(req.url.params["page[number]"])
        rows = [{"record_date": "2026-12-17", "tot_pub_debt_out_amt": "38123456789012.34"}] if page == 1 else \
               [{"record_date": "2026-12-18", "tot_pub_debt_out_amt": "null"}]
        return httpx.Response(200, json={"data": rows, "meta": {"total-pages": 2, "labels": {"tot_pub_debt_out_amt": "Total Public Debt Outstanding"}}})

    c = TreasuryConnector(client=client(handler))
    r = c.fetch("v2/accounting/od/debt_to_penny?date=record_date&value=tot_pub_debt_out_amt&scale=1e-9",
                have_until=dt.date(2026, 12, 16))
    assert r.observations[0].value == pytest.approx(38123.456789, rel=1e-9)
    assert r.observations[1].value is None
    assert "record_date:gte:" in seen[0]["filter"] and r.window_start.day == 1
    assert r.metadata.title == "Total Public Debt Outstanding"


def test_treasury_period_refuses_two_values_in_one_quarter():
    def handler(req):
        return httpx.Response(200, json={"data": [{"auction_date": "2026-02-10", "high_yield": "4.1"},
                                                  {"auction_date": "2026-03-10", "high_yield": "4.2"}],
                                         "meta": {"total-pages": 1}})
    c = TreasuryConnector(client=client(handler))
    with pytest.raises(ConnectorError, match="2 values"):
        c.fetch("v1/accounting/od/auctions_query?date=auction_date&value=high_yield&period=q&agg=error")


# ---------------------------------------------------------------- BEA
def _bea(lines):
    return {"BEAAPI": {"Results": {"Statistic": "NIPA Table", "Data": [
        {"TableName": "T10102", "LineNumber": str(n), "LineDescription": d, "TimePeriod": tp, "DataValue": v,
         "CL_UNIT": "Percentage points at an annual rate", "UNIT_MULT": "0"} for n, d, tp, v in lines]}}}


def test_bea_reads_line_and_caches_table():
    hits = []

    def handler(req):
        hits.append(1)
        return httpx.Response(200, json=_bea([(2, "Personal consumption expenditures", "2026Q2", "1.52"),
                                              (2, "Personal consumption expenditures", "2026Q3", "2.01"),
                                              (7, "Gross private domestic investment", "2026Q3", "-0.40")]))
    c = BeaConnector(api_key="k", client=client(handler))
    a = c.fetch("NIPA/T10102/Q/2?desc=Personal consumption")
    b = c.fetch("NIPA/T10102/Q/7?desc=Gross private")
    assert [(o.date, o.value) for o in a.observations] == [(dt.date(2026, 4, 1), 1.52), (dt.date(2026, 7, 1), 2.01)]
    assert b.observations[0].value == -0.40
    assert len(hits) == 1


def test_bea_refuses_renumbered_line():
    c = BeaConnector(api_key="k", client=client(lambda r: httpx.Response(200, json=_bea([(2, "Goods", "2026Q3", "1")]))))
    with pytest.raises(ConnectorError, match="renumbered"):
        c.fetch("NIPA/T10102/Q/2?desc=Personal consumption")


def test_bea_and_census_need_keys():
    with pytest.raises(ConnectorNotConfigured):
        BeaConnector(api_key="").fetch("NIPA/T10101/Q/1")
    with pytest.raises(ConnectorNotConfigured):
        CensusConnector(api_key="").fetch("resconst?category_code=STARTS")


# ---------------------------------------------------------------- Census
def test_census_parses_and_rejects_ambiguous_specs():
    table = [["cell_value", "time_slot_name", "category_code", "time", "us"],
             ["1,512", "", "UNDERCONST", "2026-10", "1"], ["(S)", "", "UNDERCONST", "2026-09", "1"]]
    c = CensusConnector(api_key="k", client=client(lambda r: httpx.Response(200, json=table)))
    r = c.fetch("resconst?category_code=UNDERCONST&data_type_code=TOTAL")
    assert [(o.date, o.value) for o in r.observations] == [(dt.date(2026, 9, 1), None), (dt.date(2026, 10, 1), 1512.0)]
    dup = table + [["9", "", "UNDERCONST", "2026-10", "1"]]
    c2 = CensusConnector(api_key="k", client=client(lambda r: httpx.Response(200, json=dup)))
    with pytest.raises(ConnectorError, match="several rows"):
        c2.fetch("resconst?category_code=UNDERCONST")


# ---------------------------------------------------------------- FHFA
CSV = """hpi_type,hpi_flavor,frequency,level,place_name,place_id,yr,period,index_nsa,index_sa,rstderr,note
traditional,purchase-only,monthly,USA or Census Division,United States,USA,2026,8,440.1,438.2,,
traditional,purchase-only,monthly,USA or Census Division,United States,USA,2026,9,441.0,,,
traditional,purchase-only,monthly,USA or Census Division,Pacific Division,DV_PAC,2026,9,500.0,499.0,,
traditional,all-transactions,quarterly,State,California,CA,2026,3,900.0,,,
"""


def test_fhfa_selects_series_from_master_file_once():
    hits = []

    def handler(req):
        hits.append(1)
        return httpx.Response(200, text=CSV)
    c = FhfaConnector(client=client(handler))
    spec = "hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id={}&index=index_sa"
    us = c.fetch(spec.format("USA"))
    pac = c.fetch(spec.format("DV_PAC"))
    assert [(o.date, o.value) for o in us.observations] == [(dt.date(2026, 8, 1), 438.2), (dt.date(2026, 9, 1), None)]
    assert pac.observations[0].value == 499.0
    assert len(hits) == 1
    st = c.fetch("hpi_type=traditional&hpi_flavor=all-transactions&frequency=quarterly&level=State&place_id=CA&index=index_nsa")
    assert st.observations[0].date == dt.date(2026, 7, 1)


def test_census_invalid_key_page_gives_clear_message():
    page = '<html><head><title>Invalid Key</title></head><body>...</body></html>'
    c = CensusConnector(api_key="bad", client=client(lambda r: httpx.Response(200, text=page)))
    with pytest.raises(ConnectorNotConfigured, match="Invalid Key.*CENSUS_API_KEY"):
        c.fetch("resconst?category_code=STARTS")


def test_census_204_means_no_rows_for_spec():
    c = CensusConnector(api_key="k", client=client(lambda r: httpx.Response(204)))
    with pytest.raises(ConnectorError, match="no rows"):
        c.fetch("resconst?category_code=STARTS&data_type_code=NOPE")


def test_bea_failure_is_cached_per_table_and_incremental_uses_recent_years():
    hits = []

    def failing(req):
        hits.append(req.url.params["Year"])
        return httpx.Response(400, text="nope")
    c = BeaConnector(api_key="k", client=client(failing))
    for line in (2, 7):
        with pytest.raises(ConnectorError):
            c.fetch(f"NIPA/T10102/Q/{line}")
    assert hits == ["ALL"]
    seen = []

    def ok(req):
        seen.append(req.url.params["Year"])
        return httpx.Response(200, json=_bea([(2, "Personal consumption expenditures", "2026Q3", "2.0")]))
    r = BeaConnector(api_key="k", client=client(ok)).fetch("NIPA/T10102/Q/2", have_until=dt.date(2026, 7, 1))
    assert seen[0].startswith("2021,") and r.window_start == dt.date(2021, 1, 1)
