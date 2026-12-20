"""FRED / ALFRED connector (https://fred.stlouisfed.org/docs/api/fred/).

* Latest values: ``fred/series/observations`` with the default real-time period (today).
* Vintage history: the same endpoint with realtime_start=1776-07-04 and
  realtime_end=9999-12-31 returns every published value with the window during which it
  was current (ALFRED). Long histories are split into realtime chunks if FRED refuses the
  request, then contiguous identical windows are merged back together.

FRED returns "." for dates with no value. These are kept as ``None`` (explicit gaps).
"""
from __future__ import annotations

import datetime as dt
import logging
import time
from typing import Any

import httpx

from app.config import get_settings
from app.connectors.base import (
    ConnectorError,
    ConnectorNotConfigured,
    FetchResult,
    RawObservation,
    SeriesMetadata,
)

log = logging.getLogger(__name__)

BASE_URL = "https://api.stlouisfed.org/fred"
PAGE_LIMIT = 100_000  # FRED maximum per request
MIN_INTERVAL = 0.55  # seconds between requests: stays under FRED's 120 requests/minute
_last_request = 0.0
EARLIEST_REALTIME = dt.date(1776, 7, 4)
LATEST_REALTIME = dt.date(9999, 12, 31)


def _parse_date(s: str) -> dt.date:
    return dt.date.fromisoformat(s)


def _parse_value(s: str) -> float | None:
    if s in (".", "", None):
        return None
    return float(s)


def _parse_last_updated(s: str | None) -> dt.datetime | None:
    # FRED format: "2024-11-13 07:39:02-06"
    if not s:
        return None
    try:
        return dt.datetime.strptime(s + "00", "%Y-%m-%d %H:%M:%S%z")
    except ValueError:
        return None


def merge_vintage_windows(rows: list[RawObservation]) -> list[RawObservation]:
    """Merge rows for the same date whose realtime windows touch and whose values match.

    Needed when a vintage history is fetched in several realtime chunks: a value that was
    current across a chunk boundary comes back as two rows.
    """
    rows = sorted(rows, key=lambda r: (r.date, r.realtime_start))
    out: list[RawObservation] = []
    for r in rows:
        if out:
            p = out[-1]
            same_value = (p.value is None and r.value is None) or (
                p.value is not None and r.value is not None and p.value == r.value
            )
            if (
                p.date == r.date
                and same_value
                and p.realtime_end is not None
                and r.realtime_start is not None
                and p.realtime_end + dt.timedelta(days=1) >= r.realtime_start
            ):
                p.realtime_end = max(p.realtime_end, r.realtime_end or p.realtime_end)
                continue
        out.append(RawObservation(r.date, r.value, r.realtime_start, r.realtime_end))
    return out


class FredConnector:
    source_code = "fred"

    def __init__(self, api_key: str | None = None, client: httpx.Client | None = None):
        settings = get_settings()
        self.api_key = api_key if api_key is not None else settings.fred_api_key
        self.timeout = settings.http_timeout_seconds
        self.max_retries = settings.http_max_retries
        self._client = client

    # ------------------------------------------------------------------ http
    def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        if not self.api_key:
            raise ConnectorNotConfigured(
                "FRED_API_KEY is not set. Get a free key at "
                "https://fred.stlouisfed.org/docs/api/api_key.html and put it in .env"
            )
        q = {**params, "api_key": self.api_key, "file_type": "json"}
        client = self._client or httpx.Client(timeout=self.timeout)
        try:
            last_exc: Exception | None = None
            global _last_request
            for attempt in range(self.max_retries + 1):
                wait = MIN_INTERVAL - (time.monotonic() - _last_request)
                if wait > 0 and self._client is None:
                    time.sleep(wait)
                _last_request = time.monotonic()
                try:
                    resp = client.get(f"{BASE_URL}/{path}", params=q)
                except httpx.HTTPError as exc:  # network problems: retry
                    last_exc = exc
                else:
                    if resp.status_code == 200:
                        return resp.json()
                    if resp.status_code in (429, 500, 502, 503, 504):
                        last_exc = ConnectorError(f"FRED HTTP {resp.status_code}")
                    else:
                        try:
                            msg = resp.json().get("error_message", resp.text)
                        except ValueError:
                            msg = resp.text
                        raise ConnectorError(f"FRED HTTP {resp.status_code}: {msg}")
                if attempt < self.max_retries:
                    time.sleep(min(2 ** attempt, 20))
            raise ConnectorError(f"FRED request failed after retries: {last_exc}")
        finally:
            if self._client is None:
                client.close()

    # ------------------------------------------------------------------ api
    def series_metadata(self, series_id: str) -> SeriesMetadata:
        data = self._get("series", {"series_id": series_id})
        items = data.get("seriess") or []
        if not items:
            raise ConnectorError(f"FRED returned no metadata for {series_id}")
        s = items[0]
        return SeriesMetadata(
            title=s.get("title"),
            units=s.get("units"),
            units_short=s.get("units_short"),
            frequency=s.get("frequency"),
            frequency_short=(s.get("frequency_short") or "").lower() or None,
            seasonal_adjustment=s.get("seasonal_adjustment"),
            last_updated=_parse_last_updated(s.get("last_updated")),
            notes=s.get("notes"),
            observation_start=_parse_date(s["observation_start"]) if s.get("observation_start") else None,
            observation_end=_parse_date(s["observation_end"]) if s.get("observation_end") else None,
        )

    def _observations(self, series_id: str, extra: dict[str, Any]) -> list[RawObservation]:
        out: list[RawObservation] = []
        offset = 0
        while True:
            data = self._get(
                "series/observations",
                {"series_id": series_id, "limit": PAGE_LIMIT, "offset": offset, "sort_order": "asc", **extra},
            )
            batch = data.get("observations") or []
            for o in batch:
                out.append(
                    RawObservation(
                        date=_parse_date(o["date"]),
                        value=_parse_value(o.get("value")),
                        realtime_start=_parse_date(o["realtime_start"]),
                        realtime_end=_parse_date(o["realtime_end"]),
                    )
                )
            total = int(data.get("count", len(batch)))
            offset += len(batch)
            if not batch or offset >= total:
                break
        return out

    def _vintage_observations(self, series_id: str) -> list[RawObservation]:
        try:
            rows = self._observations(
                series_id,
                {"realtime_start": EARLIEST_REALTIME.isoformat(), "realtime_end": LATEST_REALTIME.isoformat()},
            )
            return merge_vintage_windows(rows)
        except ConnectorError as exc:
            if "vintage" not in str(exc).lower() and "too many" not in str(exc).lower():
                raise
            log.info("FRED refused full vintage request for %s (%s); chunking", series_id, exc)
        rows = []
        start = dt.date(1990, 1, 1)
        today = dt.date.today()
        # Everything known before 1990 in one request, then 5-year realtime windows.
        windows = [(EARLIEST_REALTIME, dt.date(1989, 12, 31))]
        while start <= today:
            end = dt.date(start.year + 4, 12, 31)
            windows.append((start, min(end, LATEST_REALTIME)))
            start = dt.date(start.year + 5, 1, 1)
        windows[-1] = (windows[-1][0], LATEST_REALTIME)
        for rs, re_ in windows:
            rows.extend(
                self._observations(series_id, {"realtime_start": rs.isoformat(), "realtime_end": re_.isoformat()})
            )
        return merge_vintage_windows(rows)

    def publisher(self, series_id: str) -> tuple[str | None, str | None]:
        """Original publisher(s) and release name for a FRED series (best effort)."""
        rel = (self._get("series/release", {"series_id": series_id}).get("releases") or [{}])[0]
        if not rel.get("id"):
            return None, None
        srcs = self._get("release/sources", {"release_id": rel["id"]}).get("sources") or []
        return "; ".join(s["name"] for s in srcs if s.get("name")) or None, rel.get("name")

    def fetch(self, series_id: str, *, vintages: bool = False, with_publisher: bool = False, have_until: dt.date | None = None) -> FetchResult:
        meta = self.series_metadata(series_id)
        if with_publisher:
            try:
                meta.publisher, meta.release_name = self.publisher(series_id)
            except ConnectorError as exc:
                log.info("Could not read publisher for %s: %s", series_id, exc)
        if vintages:
            return FetchResult(meta, self._vintage_observations(series_id), is_vintage_history=True)
        return FetchResult(meta, self._observations(series_id, {}), is_vintage_history=False)
