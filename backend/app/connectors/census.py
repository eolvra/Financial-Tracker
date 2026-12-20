"""Census Bureau Economic Indicators Time Series (EITS) connector.

API: https://api.census.gov/data/timeseries/eits/<program>. Census asks for a free key
(CENSUS_API_KEY, https://api.census.gov/data/key_signup.html).

Series spec: ``<program>?<predicate>=<value>&...[&scale=<multiplier>]``, e.g.
``resconst?category_code=STARTS&data_type_code=TOTAL&seasonally_adj=yes&time_slot_id=0&for=us:*``.
``error_data=no`` is added unless the spec sets it (the ``yes`` rows are sampling errors,
not estimates). Monthly periods ("2024-05") and quarterly periods ("2024-Q2") are mapped to
the first day of the period. Once stored, refreshes request the last 5 years.
"""
from __future__ import annotations

import datetime as dt
import re

from app.config import get_settings
from app.connectors.base import ConnectorError, ConnectorNotConfigured, FetchResult, RawObservation, SeriesMetadata
from app.connectors.http import Http
from app.connectors.spec import parse_spec

BASE = "https://api.census.gov/data/timeseries/eits/"
PUBLISHER = "U.S. Census Bureau"
EARLIEST = 1950
_M = re.compile(r"^(\d{4})-(\d{2})$")
_Q = re.compile(r"^(\d{4})-?Q(\d)$")


def census_period(t: str) -> dt.date | None:
    t = t.strip()
    if m := _M.match(t):
        return dt.date(int(m.group(1)), int(m.group(2)), 1)
    if m := _Q.match(t):
        return dt.date(int(m.group(1)), 3 * (int(m.group(2)) - 1) + 1, 1)
    if re.fullmatch(r"\d{4}", t):
        return dt.date(int(t), 1, 1)
    return None


def _num(v) -> float | None:
    if v in (None, "", "(NA)", "(S)", "(X)", "(D)", "(Z)"):
        return None
    try:
        return float(str(v).replace(",", ""))
    except ValueError:
        return None


class CensusConnector:
    source_code = "census"

    def __init__(self, api_key: str | None = None, client=None):
        self.api_key = api_key if api_key is not None else get_settings().census_api_key
        self.http = Http("Census", min_interval=0.3, client=client)

    def fetch(self, series_id: str, *, vintages: bool = False, with_publisher: bool = False,
              have_until: dt.date | None = None) -> FetchResult:
        if vintages:
            raise ConnectorError("Census EITS has no vintage archive.")
        program, p = parse_spec(series_id)
        if not program:
            raise ConnectorError(f"Bad Census series spec: {series_id!r}")
        scale = float(p.pop("scale", "1"))
        p.setdefault("error_data", "no")
        window = dt.date(have_until.year - 5, 1, 1) if have_until else None
        if not self.api_key:
            raise ConnectorNotConfigured(
                "CENSUS_API_KEY is not set. Census now requires a key for every request; get a free one at "
                "https://api.census.gov/data/key_signup.html and put it in .env"
            )
        params = {"get": "cell_value,time_slot_name", **p, "time": f"from {(window.year if window else EARLIEST)}"}
        params["key"] = self.api_key
        resp = self.http.request("GET", BASE + program, params=params)
        if resp.status_code == 204:
            raise ConnectorError(
                f"Census has no rows for this spec (program '{program}', "
                + ", ".join(f"{k}={v}" for k, v in p.items()) + "): a code is probably wrong."
            )
        try:
            table = resp.json()
        except ValueError as exc:  # Census answers some errors with an HTML/text page and 200
            m = re.search(r"<title>(.*?)</title>", resp.text, re.S | re.I)
            if m and "key" in m.group(1).lower():
                raise ConnectorNotConfigured(
                    f"Census says '{m.group(1).strip()}'. Check CENSUS_API_KEY in .env (new keys must be "
                    "activated from the link in Census's email first)."
                ) from exc
            text = m.group(1).strip() if m else resp.text[:200]
            raise ConnectorError(f"Census returned a non-JSON answer: {text!r}") from exc
        if not table or len(table) < 2:
            raise ConnectorError("Census returned no rows for this spec (check the predicates).")
        header = table[0]
        iv, it = header.index("cell_value"), header.index("time")
        obs: dict[dt.date, RawObservation] = {}
        for row in table[1:]:
            d = census_period(row[it])
            if d is None:
                continue
            if d in obs:
                raise ConnectorError(
                    f"Census returned several rows for {row[it]}; the spec must narrow it to one series."
                )
            v = _num(row[iv])
            obs[d] = RawObservation(d, None if v is None else v * scale)
        md = SeriesMetadata(
            publisher=PUBLISHER,
            release_name=program,
            notes=f"Source: Census EITS API (direct), program '{program}', predicates "
                  + ", ".join(f"{k}={v}" for k, v in p.items()) + ".",
        )
        return FetchResult(md, sorted(obs.values(), key=lambda r: r.date), window_start=window)
