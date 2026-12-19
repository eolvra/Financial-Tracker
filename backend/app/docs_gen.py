"""Generates DATA_DICTIONARY.md from the catalog so the dictionary never drifts from the code.

    python -m app.cli gen-docs
"""
from __future__ import annotations

from pathlib import Path

from app.catalog import FREQUENCY_NAMES, load_dashboards, load_indicators, load_sources

HEADER = """# Data Dictionary

_Generated from `backend/app/catalog/*.yaml` by `python -m app.cli gen-docs`. Do not edit by hand:
edit the catalog and regenerate._

Units, frequency and seasonal adjustment below are the catalog's expected values. At ingest
the platform stores the source's own metadata, and the app always displays the source's
version; any mismatch is logged as a data-quality finding.

## Conventions

| Term | Meaning |
|---|---|
| **Observation** | A value published by the source for a date. Dates mark the *start* of the period (2024-01-01 = January 2024 or Q1 2024). |
| **Missing value** | The source published the date with no value (FRED "."). Stored as NULL and shown as a gap; never interpolated. |
| **Vintage** | The value as published at a point in time (`realtime_start`..`realtime_end`). Revisions open a new vintage; old ones are kept. |
| **Derived** | Calculated by this platform from observations: YoY %, period %, annualized %, rebased index, cumulative %, percentiles, spreads between series, FX rebasing, real-wage index. Always labelled "derived". |
| **Hypothetical** | Calculator/scenario output (mortgage, purchasing power with user dates). Never stored as data. |
| **Estimate / model** | Published by the source but model-based (e.g. Chauvet-Piger recession probabilities). Labelled "Model output". |
| **Commercial data** | Non-government data redistributed on FRED (e.g. Realtor.com listings). Labelled "Commercial data". |
| **YoY %** | `(value_t / value_{t-1y} - 1) * 100`, matched by calendar date (daily: within 6 days earlier). |
| **Change in rates** | Percent and percentage-point series change in **percentage points (pp)**, never in %. |
| **Percentile** | Share of observations in the window below the latest value (`scipy.stats.percentileofscore`, kind="mean"). ≥90 very high, ≥75 high, 25-75 normal, ≤25 low, ≤10 very low. |
| **3-month trend** | Rising/falling if the 3-month change exceeds half the median absolute 3-month change in the series' history; otherwise flat. |

## Quality statuses

| Status | Rule |
|---|---|
| Current | Latest observation within the normal publication lag for its frequency (daily ≤6 days, weekly ≤13, monthly ≤95, quarterly ≤230, annual ≤1000) and refreshed within 3 days |
| Delayed | Older than the normal lag (up to 15 / 31 / 150 / 330 / 1300 days), or no successful refresh for >3 days |
| Stale | Older than that |
| Under revision | The source revised stored values in the last 30 days |
| Estimated | Model output published by the source |
| Unavailable | Not available from an integrated free source, or never loaded successfully |
| Not loaded | In the catalog but not fetched yet |
"""


def render() -> str:
    inds = load_indicators()
    sources = {s["code"]: s for s in load_sources()}
    out = [HEADER]
    for dash in load_dashboards()["dashboards"]:
        out.append(f"\n## Dashboard: {dash['title']}\n\n{dash['purpose']}\n")
        for sec in dash["sections"]:
            out.append(f"\n### {sec['title']}\n")
            if sec.get("widget"):
                out.append(f"_Widget: `{sec['widget']}`._\n")
            if not sec["indicators"]:
                continue
            out.append("| Key | Indicator | Source / series | Units | Freq. | Notes |\n|---|---|---|---|---|---|")
            for k in sec["indicators"]:
                d = inds[k]
                src_name = sources[d.source]["name"].split(" (")[0] if d.source in sources else d.source
                if d.available and d.series_id:
                    source_cell = f"{src_name} [{d.series_id}]({d.source_url})"
                elif d.source == "fred":
                    source_cell = "— (no free source identified yet)"
                else:
                    source_cell = f"— (planned: {src_name})"
                notes = []
                if not d.available:
                    notes.append(f"**Unavailable.** {d.unavailable_reason}")
                if d.description:
                    notes.append(d.description)
                if d.limitations:
                    notes.append(f"_Limitations:_ {d.limitations}")
                if d.listing != "official":
                    notes.append(f"_{d.listing.title()} data._")
                if d.vintages:
                    notes.append("_ALFRED vintages stored._")
                if d.fx_quote:
                    notes.append(f"_Quoted {d.fx_quote.replace('_', ' ')}._")
                text = " ".join(notes).replace("|", "/").replace("\n", " ")
                out.append(f"| `{d.key}` | {d.name} | {source_cell} | {d.units} | {FREQUENCY_NAMES[d.frequency]} | {text} |")
            out.append("")
    used = {k for db in load_dashboards()["dashboards"] for s in db["sections"] for k in s["indicators"]}
    extra = [d for d in inds.values() if d.key not in used]
    if extra:
        out.append("\n## Supporting series (used by widgets)\n\n| Key | Indicator | FRED series | Units | Freq. |\n|---|---|---|---|---|")
        for d in extra:
            out.append(f"| `{d.key}` | {d.name} | [{d.series_id}]({d.source_url}) | {d.units} | {FREQUENCY_NAMES[d.frequency]} |")
    out.append(f"\n---\n{len(inds)} catalog entries; {sum(1 for d in inds.values() if d.available)} available from integrated sources.\n")
    return "\n".join(out)


def write(path: Path) -> None:
    path.write_text(render(), encoding="utf-8")
