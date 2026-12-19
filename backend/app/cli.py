"""Command-line entry points.

    python -m app.cli init            # run migrations + sync catalog
    python -m app.cli sync-catalog    # re-read the YAML catalog into the database
    python -m app.cli refresh [--keys a,b] [--vintages]
    python -m app.cli status          # data-quality status table
    python -m app.cli check-catalog   # validate the YAML catalog
    python -m app.cli gen-docs        # regenerate DATA_DICTIONARY.md from the catalog
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from sqlalchemy import select

from app.catalog import sync_catalog, validate_catalog
from app.db import session_scope
from app.logging_setup import configure_logging
from app.models import Indicator
from app.pipeline.ingest import recompute_all_statuses, run_refresh


def cmd_migrate() -> None:
    from alembic import command
    from alembic.config import Config

    cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    cfg.set_main_option("script_location", str(Path(__file__).resolve().parent.parent / "alembic"))
    command.upgrade(cfg, "head")


def cmd_sync() -> None:
    problems = validate_catalog()
    if problems:
        print("Catalog problems:\n  " + "\n  ".join(problems))
        sys.exit(1)
    with session_scope() as s:
        counts = sync_catalog(s)
        recompute_all_statuses(s)
    print(f"Catalog synced: {counts}")


def cmd_refresh(keys: str | None, vintages: bool) -> None:
    with session_scope() as s:
        run = run_refresh(s, keys=keys.split(",") if keys else None, vintages=vintages, trigger="cli")
        print(f"Run {run.id} [{run.mode}] {run.status}: {run.indicators_succeeded} succeeded, {run.indicators_failed} failed")
        for log in run.logs:
            if log.status != "success":
                print(f"  FAILED {log.indicator.key}: {log.error}")


def cmd_status() -> None:
    with session_scope() as s:
        rows = s.scalars(select(Indicator).order_by(Indicator.quality_status, Indicator.key)).all()
        for r in rows:
            last = r.last_observation_date.isoformat() if r.last_observation_date else "-"
            print(f"{r.quality_status.value:15} {r.key:32} {last:12} {(r.quality_notes or '')[:80]}")


def main(argv: list[str] | None = None) -> None:
    configure_logging()
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sub.add_parser("migrate")
    sub.add_parser("sync-catalog")
    sub.add_parser("check-catalog")
    sub.add_parser("status")
    sub.add_parser("gen-docs")
    r = sub.add_parser("refresh")
    r.add_argument("--keys", help="comma-separated indicator keys (default: all)")
    r.add_argument("--vintages", action="store_true", help="fetch ALFRED vintage history for vintage-tracked indicators")
    a = p.parse_args(argv)
    if a.cmd == "init":
        cmd_migrate()
        cmd_sync()
    elif a.cmd == "migrate":
        cmd_migrate()
    elif a.cmd == "sync-catalog":
        cmd_sync()
    elif a.cmd == "check-catalog":
        problems = validate_catalog()
        print("Catalog OK" if not problems else "\n".join(problems))
        sys.exit(1 if problems else 0)
    elif a.cmd == "status":
        cmd_status()
    elif a.cmd == "gen-docs":
        from app.docs_gen import write

        target = Path(__file__).resolve().parent.parent.parent / "DATA_DICTIONARY.md"
        write(target)
        print(f"Wrote {target}")
    elif a.cmd == "refresh":
        cmd_refresh(a.keys, a.vintages)


if __name__ == "__main__":
    main()
