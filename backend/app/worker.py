"""Scheduled data collection (runs as its own process / container).

    python -m app.worker

* Latest values for every available indicator at REFRESH_HOURS (default 07:00 and 17:00
  America/New_York - after most morning releases and after the market close).
* ALFRED vintage history weekly on VINTAGE_SYNC_DAY at 03:00.
* Statuses are recomputed hourly so "current" ages into "delayed"/"stale" even if
  nothing new arrives.
* On start-up, if the database has never been refreshed, an initial load runs at once.
"""
from __future__ import annotations

import logging

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import func, select

import time

from app.config import get_settings
from app.db import session_scope
from app.logging_setup import configure_logging
from app.models import Indicator, RefreshRun
from app.pipeline.ingest import recompute_all_statuses, run_refresh

log = logging.getLogger("worker")


def refresh_latest() -> None:
    with session_scope() as s:
        run_refresh(s, trigger="scheduled")


def refresh_vintages() -> None:
    with session_scope() as s:
        run_refresh(s, vintages=True, trigger="scheduled")


def refresh_local() -> None:
    from app.pipeline.panels import run_panels

    with session_scope() as s:
        run_panels(s, trigger="scheduled")


def recompute() -> None:
    with session_scope() as s:
        recompute_all_statuses(s)


def main() -> None:
    configure_logging()
    settings = get_settings()
    # The backend container runs migrations and the catalog sync on start; wait for it.
    for attempt in range(60):
        try:
            with session_scope() as s:
                if s.scalar(select(func.count(Indicator.id))):
                    break
        except Exception as exc:  # noqa: BLE001 - database not ready yet
            log.info("Waiting for database/catalog (%s)", type(exc).__name__)
        time.sleep(5)
    else:
        raise SystemExit("Database was not initialised by the backend within 5 minutes")
    with session_scope() as s:
        never = s.scalar(select(func.count(RefreshRun.id))) == 0
    if never and settings.fred_api_key:
        log.info("First start: running initial data load")
        refresh_latest()
        refresh_vintages()
    with session_scope() as s:
        no_local = s.scalar(select(func.count(RefreshRun.id)).where(RefreshRun.mode == "panels")) == 0
    if no_local:
        log.info("Loading state and metro housing data for the first time")
        refresh_local()
    if not settings.fred_api_key:
        log.warning("FRED_API_KEY is not set; scheduled refreshes will fail until it is configured")
    sched = BlockingScheduler(timezone=settings.scheduler_timezone)
    sched.add_job(refresh_latest, CronTrigger(hour=settings.refresh_hours, minute=0), id="latest", max_instances=1, coalesce=True)
    sched.add_job(refresh_vintages, CronTrigger(day_of_week=settings.vintage_sync_day, hour=3), id="vintages", max_instances=1, coalesce=True)
    # State/metro series change at most monthly (FHFA) or yearly (ACS): once a day is plenty.
    sched.add_job(refresh_local, CronTrigger(hour=int(settings.refresh_hours.split(",")[0]), minute=30), id="local", max_instances=1, coalesce=True)
    sched.add_job(recompute, CronTrigger(minute=15), id="status", max_instances=1, coalesce=True)
    log.info("Scheduler started: refresh at hours %s (%s)", settings.refresh_hours, settings.scheduler_timezone)
    sched.start()


if __name__ == "__main__":
    main()
