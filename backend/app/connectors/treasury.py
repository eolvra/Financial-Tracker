"""Treasury Fiscal Data API connector (https://fiscaldata.treasury.gov/api-documentation/).

No API key. Each indicator's series ID is a spec (see ``spec.py``):

    <endpoint>?date=<date field>&value=<value field>[&filter=<field:op:value,...>]
               [&scale=<multiplier>][&period=m|q][&agg=last|mean|error]

e.g. ``v2/accounting/od/debt_to_penny?date=record_date&value=tot_pub_debt_out_amt&scale=1e-9``.
Fiscal Data returns the string "null" for missing values; these are kept as gaps.
Once a series is stored, later refreshes request only the last ~13 months.
"""
from __future__ import annotations

import datetime as dt

from app.connectors.base import ConnectorError, FetchResult, RawObservation, SeriesMetadata
from app.connectors.http import Http
from app.connectors.spec import month_start, parse_spec, to_period

BASE = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/"
PAGE_SIZE = 10_000
PUBLISHER = "U.S. Department of the Treasury, Bureau of the Fiscal Service"


def _num(v) -> float | None:
    if v in (None, "", "null", "NULL"):
        return None
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


class TreasuryConnector:
    source_code = "treasury"

    def __init__(self, client=None):
        self.http = Http("Treasury Fiscal Data", min_interval=0.3, client=client)

    def fetch(self, series_id: str, *, vintages: bool = False, with_publisher: bool = False,
              have_until: dt.date | None = None) -> FetchResult:
        if vintages:
            raise ConnectorError("Treasury Fiscal Data has no vintage archive.")
        endpoint, p = parse_spec(series_id)
        dfield, vfield = p.get("date"), p.get("value")
        if not endpoint or not dfield or not vfield:
            raise ConnectorError(f"Bad Treasury series spec: {series_id!r}")
        filters = [f for f in (p.get("filter") or "").split(",") if f]
        window = None
        if have_until is not None:
            window = month_start(have_until - dt.timedelta(days=400))  # whole periods only
            filters.append(f"{dfield}:gte:{window.isoformat()}")
        scale = float(p.get("scale", "1"))
        rows: list[RawObservation] = []
        labels: dict = {}
        page = 1
        while True:
            params = {"fields": f"{dfield},{vfield}", "sort": dfield,
                      "page[size]": PAGE_SIZE, "page[number]": page}
            if filters:
                params["filter"] = ",".join(filters)
            data = self.http.get_json(BASE + endpoint, params=params,
                                      error_message=lambda r: (r.json().get("message") if r.headers.get("content-type", "").startswith("application/json") else r.text[:200]))
            meta = data.get("meta") or {}
            labels = meta.get("labels") or labels
            for rec in data.get("data") or []:
                v = _num(rec.get(vfield))
                rows.append(RawObservation(dt.date.fromisoformat(rec[dfield][:10]), None if v is None else v * scale))
            if page >= int(meta.get("total-pages") or 1):
                break
            page += 1
        rows = to_period(rows, p.get("period"), p.get("agg", "error"))
        md = SeriesMetadata(
            title=labels.get(vfield),
            publisher=PUBLISHER,
            release_name=endpoint,
            notes="Source: Treasury Fiscal Data API (direct)." + (f" Filter: {p['filter']}." if p.get("filter") else ""),
        )
        return FetchResult(md, rows, window_start=window)
