"""BEA API connector (https://apps.bea.gov/api/signup/). Free key (BEA_API_KEY).

Series spec: ``<dataset>/<table>/<frequency>/<line>?desc=<expected line description>``
e.g. ``NIPA/T10102/Q/2?desc=Personal consumption expenditures``.

* A whole table is requested once per refresh (Year=ALL) and shared by its lines.
* ``desc`` guards against BEA renumbering table lines: if the line's description does not
  start with the expected text the fetch fails loudly instead of loading the wrong series.
* Values are scaled to the units in the catalog only if the spec says so (``scale=``);
  BEA's own CL_UNIT and UNIT_MULT are reported as the source units.
* BEA has no vintage API; revisions (including annual and comprehensive updates) are
  tracked by the platform from the first load.
"""
from __future__ import annotations

import datetime as dt
import re

from app.config import get_settings
from app.connectors.base import ConnectorError, ConnectorNotConfigured, FetchResult, RawObservation, SeriesMetadata
from app.connectors.http import Http
from app.connectors.spec import parse_spec

URL = "https://apps.bea.gov/api/data"
PUBLISHER = "U.S. Bureau of Economic Analysis"
_PERIOD = re.compile(r"^(\d{4})(?:([QM])(\d{1,2}))?$")


def bea_period(tp: str) -> dt.date | None:
    m = _PERIOD.match(tp.strip())
    if not m:
        return None
    y, kind, n = int(m.group(1)), m.group(2), m.group(3)
    if kind == "Q":
        return dt.date(y, 3 * (int(n) - 1) + 1, 1)
    if kind == "M":
        return dt.date(y, int(n), 1)
    return dt.date(y, 1, 1)


def bea_value(v: str | None) -> float | None:
    if v is None:
        return None
    v = v.strip().replace(",", "")
    if v in ("", "---", "(NA)", "(D)", "(L)", "n.a."):
        return None
    try:
        return float(v)
    except ValueError:
        return None


class BeaConnector:
    source_code = "bea"

    def __init__(self, api_key: str | None = None, client=None):
        self.api_key = api_key if api_key is not None else get_settings().bea_api_key
        self.http = Http("BEA", min_interval=0.7, client=client, timeout=180)  # Year=ALL tables are slow to build
        self._tables: dict[tuple[str, str, str], dict] = {}

    def _table(self, dataset: str, table: str, freq: str) -> dict:
        k = (dataset, table, freq)
        if k in self._tables:
            return self._tables[k]
        if not self.api_key:
            raise ConnectorNotConfigured(
                "BEA_API_KEY is not set. Get a free key at https://apps.bea.gov/api/signup/ and put it in .env"
            )
        params = {"UserID": self.api_key, "method": "GetData", "DataSetName": dataset, "TableName": table,
                  "Frequency": freq, "Year": "ALL", "ResultFormat": "JSON"}
        data = self.http.get_json(URL, params=params)
        root = data.get("BEAAPI") or {}
        results = root.get("Results") or {}
        if isinstance(results, list):
            results = results[0] if results else {}
        err = root.get("Error") or results.get("Error")
        if err:
            detail = err.get("APIErrorDescription") or err.get("ErrorDetail") or err
            raise ConnectorError(f"BEA error for {dataset}/{table}: {detail}")
        self._tables[k] = results
        return results

    def fetch(self, series_id: str, *, vintages: bool = False, with_publisher: bool = False,
              have_until: dt.date | None = None) -> FetchResult:
        if vintages:
            raise ConnectorError("BEA has no vintage API; revisions are tracked from first load.")
        path, p = parse_spec(series_id)
        parts = path.split("/")
        if len(parts) != 4:
            raise ConnectorError(f"Bad BEA series spec: {series_id!r}")
        dataset, table, freq, line = parts
        res = self._table(dataset, table, freq)
        rows = [r for r in res.get("Data") or [] if str(r.get("LineNumber")) == line]
        if not rows:
            raise ConnectorError(f"BEA table {table} has no line {line}")
        desc = rows[0].get("LineDescription", "")
        want = p.get("desc")
        if want and not desc.lower().startswith(want.lower()):
            raise ConnectorError(
                f"BEA table {table} line {line} is now '{desc}', not '{want}'. The table may have been "
                "renumbered; update the catalog."
            )
        scale = float(p.get("scale", "1"))
        obs = {}
        for r in rows:
            d = bea_period(str(r.get("TimePeriod", "")))
            if d is None:
                continue
            v = bea_value(r.get("DataValue"))
            obs[d] = RawObservation(d, None if v is None else v * scale)
        unit = rows[0].get("CL_UNIT")
        mult = rows[0].get("UNIT_MULT")
        md = SeriesMetadata(
            title=f"{desc} ({res.get('Statistic') or table})",
            units=None,  # catalog units are authoritative; BEA unit text is noted below
            frequency_short=freq.lower(),
            publisher=PUBLISHER,
            release_name=next((n.get("NoteText") for n in res.get("Notes") or [] if n.get("NoteRef") == table), table),
            notes=f"Source: BEA API (direct), {dataset} table {table}, line {line} ('{desc}'). "
                  f"BEA unit: {unit}" + (f", unit multiplier 10^{mult}" if mult not in (None, "", "0") else "") + ".",
        )
        return FetchResult(md, sorted(obs.values(), key=lambda r: r.date))
