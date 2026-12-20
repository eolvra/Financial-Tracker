"""Indicator catalog: loads the YAML definitions and syncs them into the database.

The YAML files are the source of truth for *what* the platform tracks. Adding a new
FRED indicator is a matter of adding an entry to indicators.yaml (and optionally a
dashboard section) and running ``python -m app.cli sync-catalog``.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DataSource, Geography, Indicator, IntegrationStatus, QualityStatus, ValueType

CATALOG_DIR = Path(__file__).parent
FREQUENCY_NAMES = {"d": "Daily", "w": "Weekly", "m": "Monthly", "q": "Quarterly", "a": "Annual"}


@dataclass(frozen=True)
class IndicatorDef:
    key: str
    name: str
    source: str
    frequency: str
    units: str
    units_short: str
    category: str | None = None
    series_id: str | None = None
    geography: str = "US"
    description: str | None = None
    why_it_matters: str | None = None
    limitations: str | None = None
    vintages: bool = False
    available: bool = True
    unavailable_reason: str | None = None
    listing: str = "official"  # official | commercial | model
    fx_quote: str | None = None
    better: str = "none"
    percentile_basis: str | None = None  # level | yoy; None = derive from units
    dashboards: tuple[str, ...] = field(default_factory=tuple)

    @property
    def frequency_name(self) -> str:
        return FREQUENCY_NAMES.get(self.frequency, self.frequency)

    @property
    def source_url(self) -> str | None:
        if not self.series_id:
            return None
        if self.source == "fred":
            return f"https://fred.stlouisfed.org/series/{self.series_id}"
        if self.source == "bls":
            return f"https://data.bls.gov/timeseries/{self.series_id}"
        return {
            "treasury": "https://fiscaldata.treasury.gov/datasets/",
            "bea": "https://apps.bea.gov/iTable/?reqid=19&step=2&isuri=1&categories=survey",
            "census": "https://www.census.gov/economic-indicators/",
            "fhfa": "https://www.fhfa.gov/data/hpi/datasets",
        }.get(self.source)

    @property
    def basis(self) -> str:
        """Compare the level with history, or the year-over-year change?

        Trending series (price indexes, dollar amounts, counts that grow with the economy)
        sit near their historical maximum most of the time, so their *level* percentile says
        little. For those the platform ranks the year-over-year % change instead.
        """
        if self.percentile_basis:
            return self.percentile_basis
        return default_basis(self.units)

    @property
    def value_type(self) -> ValueType:
        return ValueType.estimate if self.listing == "model" else ValueType.actual


def default_basis(units: str | None) -> str:
    import re

    u = (units or "").lower()
    if "percent" in u or "percentage point" in u:
        return "level"
    if re.search(r"=\s*100|dollars|millions|billions|thousands|\bunits\b|\blevel\b", u):
        return "yoy"
    return "level"


def _load_yaml(name: str) -> Any:
    with open(CATALOG_DIR / name, encoding="utf-8") as fh:
        return yaml.safe_load(fh)


@lru_cache
def load_dashboards() -> dict[str, Any]:
    return _load_yaml("dashboards.yaml")


@lru_cache
def load_sources() -> list[dict[str, Any]]:
    return _load_yaml("sources.yaml")


@lru_cache
def load_geographies() -> list[dict[str, Any]]:
    return _load_yaml("geographies.yaml")


@lru_cache
def load_indicators() -> dict[str, IndicatorDef]:
    raw = _load_yaml("indicators.yaml")
    placement: dict[str, list[str]] = {}
    for dash in load_dashboards()["dashboards"]:
        for section in dash["sections"]:
            for key in section["indicators"]:
                placement.setdefault(key, [])
                if dash["slug"] not in placement[key]:
                    placement[key].append(dash["slug"])
    out: dict[str, IndicatorDef] = {}
    known = set(IndicatorDef.__dataclass_fields__)
    for item in raw:
        unknown = set(item) - known
        if unknown:
            raise ValueError(f"Indicator {item.get('key')}: unknown fields {sorted(unknown)}")
        if item["key"] in out:
            raise ValueError(f"Duplicate indicator key {item['key']}")
        if item.get("available", True) and not item.get("series_id"):
            raise ValueError(f"Indicator {item['key']}: an available indicator needs series_id")
        item = {**item, "units_short": item.get("units_short") or ""}
        out[item["key"]] = IndicatorDef(**item, dashboards=tuple(placement.get(item["key"], [])))
    return out


@dataclass(frozen=True)
class PanelDef:
    key: str
    metric: str
    name: str
    source: str
    level: str  # us | state | metro | division (metropolitan divisions) | world (every country)
    spec: str
    frequency: str
    units: str
    units_short: str = ""
    description: str | None = None
    limitations: str | None = None

    def indicator_key(self, geo_code: str) -> str:
        return f"{self.key}:{geo_code}"


@lru_cache
def load_panels() -> dict[str, PanelDef]:
    raw = _load_yaml("panels.yaml")["panels"]
    out = {}
    known = set(PanelDef.__dataclass_fields__)
    for item in raw:
        unknown = set(item) - known
        if unknown:
            raise ValueError(f"Panel {item.get('key')}: unknown fields {sorted(unknown)}")
        if item["key"] in out:
            raise ValueError(f"Duplicate panel key {item['key']}")
        out[item["key"]] = PanelDef(**item)
    return out


def validate_catalog() -> list[str]:
    """Return a list of problems (empty when the catalog is consistent)."""
    problems: list[str] = []
    inds = load_indicators()
    sources = {s["code"] for s in load_sources()}
    geos = {g["code"] for g in load_geographies()}
    for d in inds.values():
        if d.source not in sources:
            problems.append(f"{d.key}: unknown source {d.source}")
        if d.geography not in geos:
            problems.append(f"{d.key}: unknown geography {d.geography}")
        if d.percentile_basis not in (None, "level", "yoy"):
            problems.append(f"{d.key}: percentile_basis must be level or yoy")
        if d.frequency not in FREQUENCY_NAMES:
            problems.append(f"{d.key}: bad frequency {d.frequency}")
    for pnl in load_panels().values():
        if pnl.source not in sources:
            problems.append(f"panel {pnl.key}: unknown source {pnl.source}")
        if pnl.level not in ("us", "state", "metro", "division", "world"):
            problems.append(f"panel {pnl.key}: level must be us, state, metro, division or world")
        if pnl.frequency not in FREQUENCY_NAMES:
            problems.append(f"panel {pnl.key}: bad frequency {pnl.frequency}")
    dash = load_dashboards()
    for db in dash["dashboards"]:
        for s in db["sections"]:
            for k in s["indicators"]:
                if k not in inds:
                    problems.append(f"dashboard {db['slug']}/{s['id']}: unknown indicator {k}")
    for group in dash.get("landing", []):
        for k in group["indicators"]:
            if k not in inds:
                problems.append(f"landing/{group['title']}: unknown indicator {k}")
    return problems


def sync_catalog(session: Session) -> dict[str, int]:
    """Upsert sources, geographies and indicators from YAML into the database.

    Catalog-owned descriptive fields are refreshed; ingest-owned fields (freshness,
    status, source metadata) are left untouched.
    """
    counts = {"sources": 0, "geographies": 0, "indicators": 0}
    src_by_code: dict[str, DataSource] = {}
    for s in load_sources():
        row = session.scalar(select(DataSource).where(DataSource.code == s["code"]))
        if row is None:
            row = DataSource(code=s["code"])
            session.add(row)
        row.name = s["name"]
        row.organization = s["organization"]
        row.homepage_url = s.get("homepage_url")
        row.api_docs_url = s.get("api_docs_url")
        row.requires_api_key = bool(s.get("requires_api_key"))
        row.integration_status = IntegrationStatus(s.get("integration_status", "planned"))
        row.notes = s.get("notes")
        src_by_code[s["code"]] = row
        counts["sources"] += 1
    for g in load_geographies():
        row = session.scalar(select(Geography).where(Geography.code == g["code"]))
        if row is None:
            row = Geography(code=g["code"])
            session.add(row)
        row.name, row.level = g["name"], g["level"]
        row.parent_code, row.currency_code = g.get("parent_code"), g.get("currency_code")
        counts["geographies"] += 1
    session.flush()
    for d in load_indicators().values():
        row = session.scalar(select(Indicator).where(Indicator.key == d.key))
        if row is None:
            row = Indicator(key=d.key)
            session.add(row)
            # Seed descriptive metadata only on creation; ingest replaces it with the
            # source's own metadata afterwards.
            row.units = d.units
            row.frequency = d.frequency_name
        row.name = d.name
        row.source = src_by_code[d.source]
        row.source_series_id = d.series_id
        row.source_url = d.source_url
        row.geography_code = d.geography
        row.dashboards = list(d.dashboards)
        row.category = d.category
        row.units_short = d.units_short
        row.value_type = d.value_type
        row.description = d.description
        row.why_it_matters = d.why_it_matters
        row.limitations = d.limitations
        row.track_vintages = d.vintages
        row.catalog_available = d.available
        row.unavailable_reason = d.unavailable_reason
        if not d.available:
            row.quality_status = QualityStatus.unavailable
            row.quality_notes = "Not available from an integrated free source."
        elif row.quality_status in (None, QualityStatus.unavailable) and row.last_observation_date is None and not row.last_error:
            row.quality_status = QualityStatus.not_loaded
            row.quality_notes = "Not yet loaded. Run a data refresh."
        counts["indicators"] += 1
    # Catalog entries that were removed (e.g. a placeholder replaced by a widget) keep their
    # rows and any stored history, but leave every dashboard.
    keys = set(load_indicators())
    for row in session.scalars(select(Indicator).where(Indicator.panel_key.is_(None))):
        if row.key not in keys and (row.dashboards or row.catalog_available):
            row.dashboards = []
            row.catalog_available = False
            row.unavailable_reason = "No longer in the catalog (replaced or retired); stored history kept."
            row.quality_status = QualityStatus.unavailable
    session.flush()
    return counts
