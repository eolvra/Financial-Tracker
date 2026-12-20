"""BLS Public Data API v2 connector (https://www.bls.gov/developers/).

* Series IDs are BLS IDs, e.g. ``CUSR0000SETE`` (CPI motor vehicle insurance, SA).
* One query takes up to 50 series and 20 years with a (free) registration key; without a
  key BLS allows 25 series, 10 years and 25 queries a day, so the key is strongly advised.
* ``prefetch`` batches every BLS indicator of a refresh into as few queries as possible:
  a series with no stored data gets its full history (20-year chunks back to 1940), and a
  series already stored gets the last 20 years, which covers seasonal-factor revisions
  (CPI revises five years each February).
* BLS has no vintage archive. Revisions are captured by the platform's own revision
  tracking from the day the series is first loaded.
* Values of "-" (not available) are kept as explicit gaps. Annual averages (M13, Q05,
  S03) are skipped. Footnote "P" (preliminary) is kept in the notes.
"""
from __future__ import annotations

import datetime as dt
import logging

from app.config import get_settings
from app.connectors.base import ConnectorError, ConnectorNotConfigured, FetchResult, RawObservation, SeriesMetadata
from app.connectors.http import Http

log = logging.getLogger(__name__)

URL = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
EARLIEST_YEAR = 1940
PUBLISHER = "U.S. Bureau of Labor Statistics"


def period_date(year: str, period: str) -> tuple[dt.date, str] | None:
    """Map a BLS (year, period) to the period's first day and a frequency code."""
    y = int(year)
    kind, n = period[0], int(period[1:])
    if kind == "M" and 1 <= n <= 12:
        return dt.date(y, n, 1), "m"
    if kind == "Q" and 1 <= n <= 4:
        return dt.date(y, 3 * (n - 1) + 1, 1), "q"
    if kind == "S" and n in (1, 2):
        return dt.date(y, 1 if n == 1 else 7, 1), "sa"
    if kind == "A" and n == 1:
        return dt.date(y, 1, 1), "a"
    return None  # M13 / Q05 / S03 = annual averages


def parse_value(v: str | None) -> float | None:
    if v is None:
        return None
    v = v.strip().replace(",", "")
    if v in ("", "-", "(NA)", "NA"):
        return None
    try:
        return float(v)
    except ValueError:
        return None


class BlsConnector:
    source_code = "bls"

    def __init__(self, api_key: str | None = None, client=None):
        self.api_key = api_key if api_key is not None else get_settings().bls_api_key
        self.http = Http("BLS", min_interval=1.0, client=client)
        self.max_series = 50 if self.api_key else 25
        self.max_years = 20 if self.api_key else 10
        self._messages: list[str] = []
        self._cache: dict[str, tuple[list[RawObservation], SeriesMetadata, dt.date | None]] = {}

    # ------------------------------------------------------------------ http
    def _query(self, series: list[str], start: int, end: int) -> list[dict]:
        payload: dict = {"seriesid": series, "startyear": str(start), "endyear": str(end)}
        if self.api_key:
            payload |= {"registrationkey": self.api_key, "catalog": True}
        data = self.http.request("POST", URL, json=payload).json()
        status = data.get("status")
        msgs = [m for m in data.get("message") or [] if m]
        if status != "REQUEST_SUCCEEDED":
            if any("key" in m.lower() and "invalid" in m.lower() for m in msgs):
                raise ConnectorNotConfigured(
                    "BLS rejected BLS_API_KEY as invalid. New keys must be activated from the link in BLS's "
                    "email; or leave BLS_API_KEY empty to use BLS without a key (25 requests a day)."
                )
            raise ConnectorError(f"BLS {status}: {'; '.join(msgs) or 'no message'}")
        for m in msgs:  # e.g. "No Data Available for Series X Year: 1950" - informational
            log.debug("BLS: %s", m)
            self._messages.append(m)
        return (data.get("Results") or {}).get("series") or []

    def _windows(self, since_year: int) -> list[tuple[int, int]]:
        end = dt.date.today().year
        out = []
        while end >= since_year:
            start = max(since_year, end - self.max_years + 1)
            out.append((start, end))
            end = start - 1
        return out

    def _collect(self, series_ids: list[str], since_year: int) -> dict[str, tuple[list[RawObservation], SeriesMetadata]]:
        rows: dict[str, dict[dt.date, RawObservation]] = {s: {} for s in series_ids}
        meta: dict[str, SeriesMetadata] = {}
        for i in range(0, len(series_ids), self.max_series):
            batch = series_ids[i : i + self.max_series]
            for start, end in self._windows(since_year):
                for s in self._query(batch, start, end):
                    sid = s.get("seriesID")
                    if sid not in rows:
                        continue
                    if sid not in meta:
                        cat = s.get("catalog") or {}
                        meta[sid] = SeriesMetadata(
                            title=cat.get("series_title"),
                            seasonal_adjustment=cat.get("seasonality"),
                            publisher=PUBLISHER,
                            release_name=cat.get("survey_name"),
                            notes="Source: BLS Public Data API (direct).",
                        )
                    prelim = False
                    for o in s.get("data") or []:
                        pd_ = period_date(o.get("year", "0"), o.get("period", "X0"))
                        if pd_ is None:
                            continue
                        d, freq = pd_
                        meta[sid].frequency_short = meta[sid].frequency_short or freq
                        rows[sid][d] = RawObservation(d, parse_value(o.get("value")))
                        if o.get("latest") == "true" and any((f or {}).get("code") == "P" for f in o.get("footnotes") or []):
                            prelim = True
                    if prelim:
                        meta[sid].notes = (meta[sid].notes or "") + " The latest value is preliminary (BLS footnote P)."
        out = {}
        for sid, by_date in rows.items():
            if by_date:
                out[sid] = (sorted(by_date.values(), key=lambda r: r.date), meta[sid])
        return out

    # ------------------------------------------------------------------ api
    def prefetch(self, requests: list[tuple[str, dt.date | None]], vintages: bool = False) -> None:
        if vintages:
            return
        full = [s for s, have in requests if have is None]
        incr = [s for s, have in requests if have is not None]
        recent_start = dt.date.today().year - self.max_years + 1
        for ids, since, window in ((full, EARLIEST_YEAR, None), (incr, recent_start, dt.date(recent_start, 1, 1))):
            if not ids:
                continue
            for sid, (obs, meta) in self._collect(ids, since).items():
                self._cache[sid] = (obs, meta, window)

    def fetch(self, series_id: str, *, vintages: bool = False, with_publisher: bool = False,
              have_until: dt.date | None = None) -> FetchResult:
        if vintages:
            raise ConnectorError("BLS publishes no vintage archive; revisions are tracked from first load.")
        if series_id not in self._cache:
            self.prefetch([(series_id, have_until)])
        if series_id not in self._cache:
            said = [m for m in self._messages if series_id in m and "does not exist" in m.lower()]
            raise ConnectorError(
                f"BLS returned no data for series {series_id}" + (f": {said[0]}" if said else " (check the series ID).")
            )
        obs, meta, window = self._cache.pop(series_id)
        return FetchResult(meta, obs, window_start=window)
