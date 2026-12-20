"""Census American Community Survey (ACS) 1-year connector, for geographic panels.

API: https://api.census.gov/data/<year>/acs/acs1?get=NAME,<vars>&for=<geography>&key=...
(CENSUS_API_KEY). 1-year estimates exist from 2005; the standard 2020 1-year release was
not published (pandemic data quality), so 2020 is a gap.

Panel spec: ``acs1?var=<variable>``; a place's series ID adds ``&geo=<for clause>``
(``us:1``, ``state:06``, ``metropolitan statistical area/micropolitan statistical area:31080``).

``prefetch_panels`` downloads each (year, geography level) once with every variable the
refresh needs, so a full refresh is about 20 years x 3 levels requests. Census sentinel
values (negative numbers such as -666666666, meaning "not available") are stored as gaps.
Only metropolitan areas are kept (micropolitan areas are excluded). Level ``division`` loads
the metropolitan divisions of the 11 largest metros, each linked to its metro area; FHFA
publishes home price indexes for those metros only by division, so this is what lets the
two sources meet.
"""
from __future__ import annotations

import datetime as dt
import logging

from app.config import get_settings
from app.connectors.base import ConnectorError, ConnectorNotConfigured, FetchResult, Place, RawObservation, SeriesMetadata
from app.connectors.spec import parse_spec
from app.geo import DIVISION_PARENT_2023, STATES, division_parent, metro_code, state_code

log = logging.getLogger(__name__)

URL = "https://api.census.gov/data/{year}/acs/acs1"
FIRST_YEAR = 2005
METRO = "metropolitan statistical area/micropolitan statistical area"
DIVISION = "metropolitan division"
FOR = {"us": "us:1", "state": "state:*", "metro": f"{METRO}:*", "division": f"{DIVISION}:*"}
IN = {"division": f"{METRO}:*"}  # divisions are nested in their metro area
GEO_COL = {"us": "us", "state": "state", "metro": METRO, "division": DIVISION}
PUBLISHER = "U.S. Census Bureau (American Community Survey)"


def _num(v) -> float | None:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return None if x < 0 else x  # negative = Census "not available" sentinels


class CensusAcsConnector:
    source_code = "census_acs"

    def __init__(self, api_key: str | None = None, client=None):
        from app.connectors.http import Http

        self.api_key = api_key if api_key is not None else get_settings().census_api_key
        self.http = Http("Census ACS", min_interval=0.3, client=client, timeout=90)
        # (level, year) -> {geo id: {"NAME": ..., var: value}}
        self._tables: dict[tuple[str, int], dict[str, dict[str, str]]] = {}
        self._vars: dict[str, set[str]] = {}
        self.missing_years: dict[str, list[int]] = {}
        self._level_errors: dict[str, ConnectorError] = {}

    def _years(self) -> list[int]:
        return list(range(FIRST_YEAR, dt.date.today().year))

    def _download(self, level: str, variables: set[str]) -> None:
        if not self.api_key:
            raise ConnectorNotConfigured(
                "CENSUS_API_KEY is not set. Get a free key at https://api.census.gov/data/key_signup.html"
            )
        missing = []
        for year in self._years():
            if (level, year) in self._tables:
                continue
            params = {"get": ",".join(["NAME", *sorted(variables)]), "for": FOR[level], "key": self.api_key}
            if level in IN:
                params["in"] = IN[level]
            table = self._get(year, params)
            if table is None and level == "division":
                # Recent years reject a wildcard metro ("wildcard not allowed ... in geography
                # hierarchy"): ask metro by metro for the metros that have divisions.
                table = []
                for cbsa in sorted(set(DIVISION_PARENT_2023.values())):
                    part = self._get(year, {**params, "in": f"{METRO}:{cbsa}"})
                    if part:
                        table = table or [part[0]]
                        table.extend(part[1:])
            if not table:
                missing.append(year)  # not released (2020, or the current year before September)
                continue
            header = table[0]
            gcol = header.index(GEO_COL[level])
            self._tables[(level, year)] = {row[gcol]: dict(zip(header, row)) for row in table[1:]}
        self.missing_years[level] = missing
        if not any(k[0] == level for k in self._tables):
            raise ConnectorError(f"Census ACS returned no data for level '{level}' in any year {FIRST_YEAR}-")

    def _get(self, year: int, params: dict) -> list | None:
        """One ACS query; None when the Census says that year/geography does not exist (400/404)."""
        try:
            resp = self.http.request("GET", URL.format(year=year), params=params)
        except ConnectorError as exc:
            if "HTTP 404" not in str(exc) and "HTTP 400" not in str(exc):
                raise  # network trouble is an error, never a silently missing year
            return None  # not published (2020), not released yet, or geography not offered
        if resp.status_code != 200:
            return None
        try:
            return resp.json() or None
        except ValueError:
            if "invalid key" in resp.text.lower():
                raise ConnectorNotConfigured("Census rejected CENSUS_API_KEY (Invalid Key). Check the key in .env.") from None
            return None

    def prefetch_panels(self, requests: list[tuple[str, str]]) -> None:
        for spec, level in requests:
            _, p = parse_spec(spec)
            self._vars.setdefault(level, set()).add(p["var"])
        for level, variables in self._vars.items():
            try:
                self._download(level, variables)
            except ConnectorNotConfigured:
                raise
            except ConnectorError as exc:
                # One geography level failing (e.g. divisions) must not stop the others;
                # the panels of that level report this error.
                self._level_errors[level] = exc

    def _ensure(self, level: str, var: str) -> None:
        if level in self._level_errors:
            raise self._level_errors[level]
        if not any(k[0] == level for k in self._tables) or var not in self._vars.get(level, set()):
            self._vars.setdefault(level, set()).add(var)
            self._tables = {k: v for k, v in self._tables.items() if k[0] != level}
            self._download(level, self._vars[level])

    def discover(self, spec: str, level: str) -> list[Place]:
        _, p = parse_spec(spec)
        self._ensure(level, p["var"])
        latest = max(y for (lv, y) in self._tables if lv == level)
        places = []
        for gid, row in sorted(self._tables[(level, latest)].items()):
            name = row.get("NAME", gid)
            if level == "us":
                code, name, lvl = "US", "United States", "country"
            elif level == "state":
                if gid not in STATES:
                    continue  # Puerto Rico
                code, lvl = state_code(STATES[gid][0]), "state"
            elif level == "division":
                cbsa = row.get(METRO)
                name = name.split(";")[0].strip().removesuffix(" Metro Division").removesuffix(" Metropolitan Division")
                places.append(Place(series_id=f"{spec}&geo={DIVISION}:{gid}", code=metro_code(gid), name=name,
                                    level="metro_division",
                                    parent=division_parent(gid) or (metro_code(cbsa) if cbsa else None)))
                continue
            else:
                if not name.endswith("Metro Area"):
                    continue  # skip micropolitan areas
                code, name, lvl = metro_code(gid), name.removesuffix(" Metro Area"), "metro"
            places.append(Place(series_id=f"{spec}&geo={FOR[level].split(':')[0]}:{gid}", code=code, name=name, level=lvl))
        return places

    def fetch(self, series_id: str, *, vintages: bool = False, with_publisher: bool = False,
              have_until: dt.date | None = None) -> FetchResult:
        if vintages:
            raise ConnectorError("The ACS has no vintage archive; each year is published once.")
        _, p = parse_spec(series_id)
        var, geo = p.get("var"), p.get("geo", "")
        gtype, _, gid = geo.rpartition(":")
        level = {v.split(":")[0]: k for k, v in FOR.items()}.get(gtype)
        if not var or level is None:
            raise ConnectorError(f"Bad ACS series spec: {series_id!r}")
        self._ensure(level, var)
        rows = []
        for (lv, year), table in sorted(self._tables.items()):
            if lv != level or gid not in table:
                continue
            rows.append(RawObservation(dt.date(year, 1, 1), _num(table[gid].get(var))))
        if not rows:
            raise ConnectorError(f"Census ACS has no rows for {geo} ({var})")
        gaps = self.missing_years.get(level) or []
        md = SeriesMetadata(
            frequency_short="a",
            publisher=PUBLISHER,
            release_name="American Community Survey 1-year estimates",
            notes=f"Source: Census ACS 1-year API (direct), variable {var}."
                  + (f" Years not available from the ACS 1-year API: {', '.join(map(str, gaps))}." if gaps else ""),
        )
        return FetchResult(md, rows)
