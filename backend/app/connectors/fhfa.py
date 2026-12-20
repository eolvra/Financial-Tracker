"""FHFA House Price Index connector (https://www.fhfa.gov/data/hpi/datasets). No key.

Reads FHFA's HPI master file (one CSV with every published HPI series), downloaded once
per refresh and shared by all FHFA indicators.

Series spec (columns of the master file):
``hpi_type=traditional&hpi_flavor=purchase-only&frequency=monthly&level=USA or Census Division&place_id=USA&index=index_sa``

``index`` is ``index_sa`` or ``index_nsa``. Monthly rows (period 1-12) and quarterly rows
(period 1-4) map to the first day of the period. Rows with an empty index are gaps.
"""
from __future__ import annotations

import csv
import datetime as dt
import io

from app.connectors.base import ConnectorError, FetchResult, RawObservation, SeriesMetadata
from app.connectors.http import Http
from app.connectors.spec import parse_spec

URL = "https://www.fhfa.gov/hpi/download/monthly/hpi_master.csv"
PUBLISHER = "Federal Housing Finance Agency"
MATCH_COLS = ("hpi_type", "hpi_flavor", "frequency", "level", "place_id")


class FhfaConnector:
    source_code = "fhfa"

    def __init__(self, client=None):
        self.http = Http("FHFA", min_interval=0.5, client=client, timeout=120)  # large CSV
        self._rows: list[dict[str, str]] | None = None

    def _master(self) -> list[dict[str, str]]:
        if self._rows is None:
            text = self.http.request("GET", URL).text
            rows = list(csv.DictReader(io.StringIO(text.lstrip("\ufeff"))))
            if not rows or "index_nsa" not in rows[0]:
                raise ConnectorError("FHFA master file did not have the expected columns (index_nsa missing).")
            self._rows = rows
        return self._rows

    def fetch(self, series_id: str, *, vintages: bool = False, with_publisher: bool = False,
              have_until: dt.date | None = None) -> FetchResult:
        if vintages:
            raise ConnectorError("FHFA publishes no vintage archive here.")
        _, p = parse_spec(series_id)
        col = p.get("index", "index_sa")
        want = {k: p[k] for k in MATCH_COLS if k in p}
        if len(want) < len(MATCH_COLS):
            raise ConnectorError(f"FHFA spec must set {', '.join(MATCH_COLS)}: {series_id!r}")
        sel = [r for r in self._master() if all((r.get(k) or "").strip() == v for k, v in want.items())]
        if not sel:
            raise ConnectorError(f"No FHFA series matches {want}")
        monthly = want["frequency"] == "monthly"
        obs: dict[dt.date, RawObservation] = {}
        for r in sel:
            y, n = int(r["yr"]), int(r["period"])
            d = dt.date(y, n, 1) if monthly else dt.date(y, 3 * (n - 1) + 1, 1)
            raw = (r.get(col) or "").strip()
            v = float(raw) if raw not in ("", "NA", ".") else None
            if d in obs:
                raise ConnectorError(f"FHFA master file has two rows for {d} in {want}")
            obs[d] = RawObservation(d, v)
        place = sel[0].get("place_name")
        md = SeriesMetadata(
            title=f"FHFA HPI ({want['hpi_flavor']}, {want['frequency']}), {place}",
            seasonal_adjustment="Seasonally adjusted" if col == "index_sa" else "Not seasonally adjusted",
            frequency_short="m" if monthly else "q",
            publisher=PUBLISHER,
            release_name="FHFA House Price Index",
            notes=f"Source: FHFA HPI master file (direct), {place}, {col}.",
        )
        return FetchResult(md, sorted(obs.values(), key=lambda r: r.date))
