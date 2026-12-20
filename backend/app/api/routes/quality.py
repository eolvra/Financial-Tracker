from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.db import get_db
from app.models import DataQualityIssue, Indicator, RefreshLog, RefreshRun

router = APIRouter(prefix="/quality", tags=["data quality"])


def _run(r: RefreshRun) -> dict:
    return {
        "id": r.id, "trigger": r.trigger, "mode": r.mode, "status": r.status,
        "started_at": r.started_at.isoformat() if r.started_at else None,
        "finished_at": r.finished_at.isoformat() if r.finished_at else None,
        "attempted": r.indicators_attempted, "succeeded": r.indicators_succeeded, "failed": r.indicators_failed,
        "message": r.message,
    }


@router.get("/summary")
def summary(local: bool = False, db: Session = Depends(get_db)):
    """National indicators by default; ``local=true`` for the generated state/metro series."""
    scope = Indicator.panel_key.is_not(None) if local else Indicator.panel_key.is_(None)
    counts = dict(db.execute(select(Indicator.quality_status, func.count()).where(scope).group_by(Indicator.quality_status)).all())
    mode = RefreshRun.mode == "panels" if local else RefreshRun.mode != "panels"
    last = db.scalar(select(RefreshRun).where(mode).order_by(RefreshRun.id.desc()).limit(1))
    rows = db.scalars(select(Indicator).where(scope).order_by(Indicator.quality_status, Indicator.key)).all()
    local_counts = dict(db.execute(select(Indicator.quality_status, func.count())
                                   .where(Indicator.panel_key.is_not(None)).group_by(Indicator.quality_status)).all())
    return {
        "scope": "local" if local else "national",
        "status_counts": {k.value: v for k, v in counts.items()},
        "local_status_counts": {k.value: v for k, v in local_counts.items()},
        "last_run": _run(last) if last else None,
        "indicators": [
            {"key": i.key, "name": i.name, "status": i.quality_status.value, "notes": i.quality_notes,
             "last_observation_date": i.last_observation_date.isoformat() if i.last_observation_date else None,
             "last_successful_update": i.last_successful_update.isoformat() if i.last_successful_update else None,
             "last_error": i.last_error, "available": i.catalog_available}
            for i in rows
        ],
    }


@router.get("/runs")
def runs(limit: int = Query(20, le=200), db: Session = Depends(get_db)):
    return [_run(r) for r in db.scalars(select(RefreshRun).order_by(RefreshRun.id.desc()).limit(limit))]


@router.get("/runs/{run_id}")
def run_detail(run_id: int, db: Session = Depends(get_db)):
    r = db.get(RefreshRun, run_id)
    if not r:
        return {}
    logs = db.scalars(
        select(RefreshLog).options(joinedload(RefreshLog.indicator)).where(RefreshLog.run_id == run_id).order_by(RefreshLog.id)
    ).all()
    return _run(r) | {"logs": [
        {"indicator": l.indicator.key, "status": l.status, "received": l.rows_received, "inserted": l.rows_inserted,
         "revised": l.rows_revised, "unchanged": l.rows_unchanged, "error": l.error, "duration_ms": l.duration_ms}
        for l in logs
    ]}


@router.get("/issues")
def issues(key: str | None = None, include_resolved: bool = False, limit: int = Query(200, le=1000),
           db: Session = Depends(get_db)):
    q = select(DataQualityIssue).options(joinedload(DataQualityIssue.indicator)).order_by(DataQualityIssue.id.desc())
    if not include_resolved:
        q = q.where(DataQualityIssue.resolved.is_(False))
    if key:
        q = q.join(Indicator).where(Indicator.key == key)
    return [
        {"id": i.id, "indicator": i.indicator.key, "check": i.check, "severity": i.severity,
         "observation_date": i.observation_date.isoformat() if i.observation_date else None,
         "detail": i.detail, "context": i.context, "created_at": i.created_at.isoformat(), "resolved": i.resolved}
        for i in db.scalars(q.limit(limit))
    ]
