"""Shared HTTP helper for connectors: retries on network errors, 429 and 5xx, a minimum
interval between requests per host, and API keys kept out of error messages."""
from __future__ import annotations

import time
from typing import Any

import httpx

from app.config import get_settings
from app.connectors.base import ConnectorError
from app.logging_setup import redact

_last_request: dict[str, float] = {}
RETRY_STATUS = (429, 500, 502, 503, 504)


class Http:
    def __init__(self, name: str, *, min_interval: float = 0.0, client: httpx.Client | None = None,
                 headers: dict[str, str] | None = None, timeout: float | None = None):
        s = get_settings()
        self.name = name
        self.min_interval = min_interval
        self.timeout = max(timeout or 0, s.http_timeout_seconds)
        self.max_retries = s.http_max_retries
        self._client = client
        self.headers = {"User-Agent": "FIP-personal-dashboard/1.0", **(headers or {})}

    def request(self, method: str, url: str, *, error_message=None, **kw: Any) -> httpx.Response:
        client = self._client or httpx.Client(timeout=self.timeout, follow_redirects=True, headers=self.headers)
        try:
            last: str | None = None
            for attempt in range(self.max_retries + 1):
                if self._client is None and self.min_interval:
                    wait = self.min_interval - (time.monotonic() - _last_request.get(self.name, 0.0))
                    if wait > 0:
                        time.sleep(wait)
                _last_request[self.name] = time.monotonic()
                try:
                    resp = client.request(method, url, **kw)
                except httpx.HTTPError as exc:
                    last = f"{type(exc).__name__}: {exc}"
                else:
                    if resp.status_code in (200, 204):  # 204 = valid query, no rows (Census)
                        return resp
                    if resp.status_code not in RETRY_STATUS:
                        detail = error_message(resp) if error_message else resp.text[:300]
                        raise ConnectorError(redact(f"{self.name} HTTP {resp.status_code}: {detail}"))
                    last = f"HTTP {resp.status_code}"
                if attempt < self.max_retries and self._client is None:
                    time.sleep(min(2 ** attempt, 20))
            raise ConnectorError(redact(f"{self.name} request failed after retries: {last}"))
        finally:
            if self._client is None:
                client.close()

    def get_json(self, url: str, **kw: Any) -> Any:
        resp = self.request("GET", url, **kw)
        try:
            return resp.json()
        except ValueError as exc:
            raise ConnectorError(f"{self.name} returned something that is not JSON: {resp.text[:200]!r}") from exc
