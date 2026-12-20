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


def _sync_first(s) -> None:
    """Load catalog changes (new indicators after a `git pull`) before refreshing."""
    problems = validate_catalog()
    if problems:
        print("Catalog problems:\n  " + "\n  ".join(problems))
        sys.exit(1)
    sync_catalog(s)
    s.flush()


def _split_keys(keys: str | None) -> list[str] | None:
    # PowerShell turns an unquoted a,b,c into separate words; accept commas and spaces.
    return [k for k in keys.replace(",", " ").split() if k] if keys else None


def cmd_refresh(keys: str | None, vintages: bool) -> None:
    with session_scope() as s:
        _sync_first(s)
        wanted = _split_keys(keys)
        if wanted:
            from app.pipeline.ingest import select_indicators

            found = {i.key for i in select_indicators(s, wanted, vintages)}
            for k in wanted:
                if k not in found:
                    print(f"  Not refreshed: '{k}' is not a loadable indicator key (unknown, unavailable or a local panel)")
        run = run_refresh(s, keys=wanted, vintages=vintages, trigger="cli")
        print(f"Run {run.id} [{run.mode}] {run.status}: {run.indicators_succeeded} succeeded, {run.indicators_failed} failed")
        for log in run.logs:
            if log.status != "success":
                print(f"  FAILED {log.indicator.key}: {log.error}")


def cmd_refresh_local(panels: str | None) -> None:
    from app.pipeline.panels import run_panels

    with session_scope() as s:
        _sync_first(s)
        run = run_panels(s, keys=_split_keys(panels), trigger="cli")
        print(f"Run {run.id} [local] {run.status}: {run.indicators_succeeded} place series loaded, {run.indicators_failed} failed")
        if run.message:
            print(run.message.rstrip())
        failed = [l for l in run.logs if l.status != "success"]
        for log in failed[:30]:
            print(f"  FAILED {log.indicator.key}: {log.error}")
        if len(failed) > 30:
            print(f"  ... and {len(failed) - 30} more (see the Data quality page, Local tab)")


def cmd_status() -> None:
    with session_scope() as s:
        rows = s.scalars(select(Indicator).order_by(Indicator.quality_status, Indicator.key)).all()
        for r in rows:
            last = r.last_observation_date.isoformat() if r.last_observation_date else "-"
            print(f"{r.quality_status.value:15} {r.key:32} {last:12} {(r.quality_notes or '')[:80]}")


def cmd_verify_sources(sources: str | None) -> int:
    """Fetch every available indicator of the given sources (default: all but FRED) and print
    what came back. Nothing is stored. Used to verify a connector against the live API."""
    from app.catalog import load_indicators
    from app.connectors import get_connector

    wanted = set(sources.split(",")) if sources else None
    defs = [d for d in load_indicators().values()
            if d.available and d.series_id and (d.source in wanted if wanted else d.source != "fred")]
    failures = 0
    conns: dict = {}
    by_source: dict[str, list] = {}
    for d in defs:
        by_source.setdefault(d.source, []).append(d)
    for code, ds in by_source.items():
        print(f"== {code} ({len(ds)} indicators)")
        try:
            conns[code] = conn = get_connector(code)
            if hasattr(conn, "prefetch"):
                conn.prefetch([(d.series_id, None) for d in ds])
        except Exception as exc:  # noqa: BLE001
            print(f"   connector not usable: {exc}")
            failures += len(ds)
            continue
        for d in ds:
            try:
                r = conn.fetch(d.series_id)
                vals = [o for o in r.observations if o.value is not None]
                if not vals:
                    raise RuntimeError("no non-empty observations")
                print(f"   OK   {d.key:32s} {len(r.observations):6d} obs  {vals[0].date} .. {vals[-1].date}  latest {vals[-1].value:g}")
            except Exception as exc:  # noqa: BLE001
                failures += 1
                print(f"   FAIL {d.key:32s} {exc}")
    print(f"{len(defs) - failures} of {len(defs)} indicators verified")
    return 1 if failures else 0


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
    r.add_argument("--keys", nargs="+", help="comma-separated indicator keys (default: all)")
    r.add_argument("--vintages", action="store_true", help="fetch ALFRED vintage history for vintage-tracked indicators")
    rl = sub.add_parser("refresh-local", help="refresh state and metro housing series (geographic panels)")
    rl.add_argument("--panels", nargs="+", help="comma-separated panel keys (default: all; see catalog/panels.yaml)")
    v = sub.add_parser("verify-sources", help="fetch (without storing) every indicator of the given sources")
    v.add_argument("--sources", help="comma-separated source codes (default: every source except fred)")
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
        cmd_refresh(" ".join(a.keys) if a.keys else None, a.vintages)
    elif a.cmd == "refresh-local":
        cmd_refresh_local(" ".join(a.panels) if a.panels else None)
    elif a.cmd == "verify-sources":
        sys.exit(cmd_verify_sources(a.sources))


if __name__ == "__main__":
    main()
