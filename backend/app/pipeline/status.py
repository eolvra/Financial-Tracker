"""Data-quality status for an indicator, derived from freshness, revisions and errors."""
from __future__ import annotations

import datetime as dt

from app.models import QualityStatus

# Maximum age (days) of the latest *observation date* before an indicator counts as
# delayed / stale. Observation dates mark the start of the period (e.g. 2024-01-01 for
# January or Q1), and official data are published weeks after the period ends, so the
# limits include the normal publication lag.
FRESHNESS_LIMITS = {
    "d": (6, 15),
    "w": (13, 31),
    "m": (95, 150),    # e.g. PCE for October is published at the end of November
    "q": (230, 330),   # GDP advance estimate ~4 weeks after quarter end
    "a": (1000, 1300), # e.g. 2024 median household income published September 2025
}
FREQ_FROM_NAME = {"daily": "d", "weekly": "w", "monthly": "m", "quarterly": "q", "annual": "a"}
REVISION_WINDOW_DAYS = 30


def freq_code(frequency: str | None) -> str | None:
    if not frequency:
        return None
    f = frequency.strip().lower()
    if f in FRESHNESS_LIMITS:
        return f
    for name, code in FREQ_FROM_NAME.items():
        if f.startswith(name):
            return code
    if f.startswith("biweekly"):
        return "w"
    if f.startswith("semiannual"):
        return "a"
    return None


def compute_status(
    *,
    catalog_available: bool,
    frequency: str | None,
    last_observation_date: dt.date | None,
    last_successful_update: dt.datetime | None,
    last_revision_at: dt.datetime | None,
    last_error: str | None,
    is_model_estimate: bool,
    now: dt.datetime | None = None,
) -> tuple[QualityStatus, str]:
    now = now or dt.datetime.now(dt.UTC)
    if not catalog_available:
        return QualityStatus.unavailable, "Not available from an integrated free source."
    if last_observation_date is None:
        if last_error:
            return QualityStatus.unavailable, f"Never loaded successfully: {last_error}"
        return QualityStatus.not_loaded, "Not yet loaded. Run a data refresh."
    notes: list[str] = []
    if last_error:
        notes.append(f"Most recent refresh failed: {last_error}")
    code = freq_code(frequency) or "m"
    current_lim, stale_lim = FRESHNESS_LIMITS[code]
    age = (now.date() - last_observation_date).days
    if age > stale_lim:
        notes.insert(0, f"Latest observation is {age} days old (expected within {current_lim}).")
        return QualityStatus.stale, " ".join(notes)
    if age > current_lim:
        notes.insert(0, f"Latest observation is {age} days old; publication may be delayed.")
        return QualityStatus.delayed, " ".join(notes)
    if last_successful_update and (now - last_successful_update).days > 3:
        notes.insert(0, f"Data has not been refreshed for {(now - last_successful_update).days} days.")
        return QualityStatus.delayed, " ".join(notes)
    if last_revision_at and (now - last_revision_at).days <= REVISION_WINDOW_DAYS:
        notes.insert(0, f"Values were revised by the source on {last_revision_at.date().isoformat()}.")
        return QualityStatus.under_revision, " ".join(notes)
    if is_model_estimate:
        notes.insert(0, "Model-based estimate published by the source, not a direct observation.")
        return QualityStatus.estimated, " ".join(notes)
    return QualityStatus.current, " ".join(notes) or "Up to date."
