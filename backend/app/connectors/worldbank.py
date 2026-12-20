"""World Bank Indicators API connector (https://datahelpdesk.worldbank.org/knowledgebase/articles/889392).
No key.

Used for the international panels (catalog/panels.yaml, level ``world``): one World
Development Indicators series for every country. Each indicator is downloaded once per
refresh for all countries (``/v2/country/all/indicator/<id>``) and shared by every place.

Panel spec: ``wdi?indicator=<WDI code>``; a place's series ID adds ``&country=<ISO3>``.
Regional and income-group aggregates (World, Euro area, High income ...) are excluded:
only individual economies are listed. Missing values stay missing (never filled in).
"""
from __future__ import annotations

import datetime as dt
import logging

from app.connectors.base import ConnectorError, FetchResult, Place, RawObservation, SeriesMetadata
from app.connectors.http import Http
from app.connectors.spec import parse_spec

log = logging.getLogger(__name__)

BASE = "https://api.worldbank.org/v2"
FIRST_YEAR = 1990
PUBLISHER = "World Bank (World Development Indicators)"


def country_code(iso3: str) -> str:
    """Platform geography code: ISO 3166-1 alpha-3, except the United States, which is ``US``."""
    return "US" if iso3 == "USA" else iso3


def _error(payload) -> str | None:
    # Errors come back as HTTP 200 with [{"message": [{"id": "120", "key": "...", "value": "..."}]}]
    if isinstance(payload, list) and payload and isinstance(payload[0], dict) and "message" in payload[0]:
        msgs = payload[0]["message"] or [{}]
        return "; ".join(f"{m.get('key', '')}: {m.get('value', '')}".strip(": ") for m in msgs)
    return None


class WorldBankConnector:
    source_code = "worldbank"

    def __init__(self, client=None):
        self.http = Http("World Bank", min_interval=0.3, client=client, timeout=120)
        self._economies: dict[str, str] | None = None  # ISO3 -> name (aggregates excluded)
        self._data: dict[str, dict[str, dict[int, float | None]]] = {}  # indicator -> ISO3 -> year -> value
        self._meta: dict[str, dict] = {}
        self._errors: dict[str, ConnectorError] = {}  # indicator -> download error (reported by its panels)

    def _get_all(self, path: str, params: dict) -> tuple[dict, list]:
        rows: list = []
        page, pages, meta = 1, 1, {}
        while page <= pages:
            resp = self.http.request("GET", f"{BASE}/{path}", params={**params, "format": "json", "page": page})
            try:
                payload = resp.json()
            except ValueError:
                raise ConnectorError(f"World Bank returned non-JSON for {path}: {resp.text[:200]}") from None
            err = _error(payload)
            if err:
                raise ConnectorError(f"World Bank rejected {path}: {err}")
            if not isinstance(payload, list) or len(payload) < 2:
                raise ConnectorError(f"World Bank returned no data for {path}")
            meta = payload[0]
            pages = int(meta.get("pages") or 1)
            rows.extend(payload[1] or [])
            page += 1
        return meta, rows

    def economies(self) -> dict[str, str]:
        if self._economies is None:
            _, rows = self._get_all("country", {"per_page": 400})
            self._economies = {
                r["id"]: r["name"].strip() for r in rows
                if r.get("id") and (r.get("region") or {}).get("value", "").strip() != "Aggregates"
            }
            if len(self._economies) < 150:
                raise ConnectorError(f"World Bank country list looks incomplete ({len(self._economies)} economies)")
        return self._economies

    def _indicator(self, code: str) -> dict[str, dict[int, float | None]]:
        if code in self._errors:
            raise self._errors[code]
        if code not in self._data:
            meta, rows = self._get_all(f"country/all/indicator/{code}",
                                       {"per_page": 20000, "date": f"{FIRST_YEAR}:{dt.date.today().year}"})
            econ = self.economies()
            out: dict[str, dict[int, float | None]] = {}
            for r in rows:
                iso3 = r.get("countryiso3code") or ""
                if iso3 not in econ:
                    continue  # aggregates (World, income groups, regions)
                try:
                    year = int(r["date"])
                except (KeyError, TypeError, ValueError):
                    continue
                v = r.get("value")
                out.setdefault(iso3, {})[year] = None if v is None else float(v)
            if not out:
                raise ConnectorError(f"World Bank indicator {code} has no country data")
            self._data[code] = out
            self._meta[code] = {"lastupdated": meta.get("lastupdated"),
                                "name": (rows[0].get("indicator") or {}).get("value") if rows else None}
        return self._data[code]

    def prefetch_panels(self, requests: list[tuple[str, str]]) -> None:
        for spec, _level in requests:
            _, p = parse_spec(spec)
            try:
                self._indicator(p["indicator"])
            except ConnectorError as exc:
                # One retired or failing indicator must not block the others.
                self._errors[p["indicator"]] = exc

    def discover(self, spec: str, level: str) -> list[Place]:
        _, p = parse_spec(spec)
        data = self._indicator(p["indicator"])
        econ = self.economies()
        places = []
        for iso3 in sorted(data):
            if not any(v is not None for v in data[iso3].values()):
                continue  # no observations at all for this economy
            places.append(Place(series_id=f"{spec}&country={iso3}", code=country_code(iso3),
                                name=econ[iso3], level="country"))
        return places

    def fetch(self, series_id: str, *, vintages: bool = False, with_publisher: bool = False,
              have_until: dt.date | None = None) -> FetchResult:
        if vintages:
            raise ConnectorError("The World Bank API serves the current release only (no vintages here).")
        _, p = parse_spec(series_id)
        code, iso3 = p.get("indicator"), p.get("country")
        if not code or not iso3:
            raise ConnectorError(f"Bad World Bank series spec: {series_id!r}")
        data = self._indicator(code).get(iso3)
        if not data:
            raise ConnectorError(f"World Bank has no {code} data for {iso3}")
        rows = [RawObservation(dt.date(y, 1, 1), v) for y, v in sorted(data.items())]
        # Trailing years with no value yet are "not published", not gaps: drop them.
        while rows and rows[-1].value is None:
            rows.pop()
        while rows and rows[0].value is None:
            rows.pop(0)  # the series simply starts later for this economy
        if not rows:
            raise ConnectorError(f"World Bank has no {code} values for {iso3}")
        m = self._meta.get(code, {})
        last = None
        if m.get("lastupdated"):
            try:
                last = dt.datetime.fromisoformat(m["lastupdated"]).replace(tzinfo=dt.UTC)
            except ValueError:
                last = None
        md = SeriesMetadata(frequency_short="a", publisher=PUBLISHER, release_name="World Development Indicators",
                            last_updated=last,
                            notes=f"Source: World Bank Indicators API (direct), indicator {code}"
                                  + (f" ({m['name']})" if m.get("name") else "") + ".")
        return FetchResult(md, rows)
