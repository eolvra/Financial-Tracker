from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.analytics.cycles import list_periods
from app.analytics.transforms import TRANSFORMS
from app.catalog import load_dashboards
from app.config import get_settings
from app.db import get_db
from app.models import DataSource, Geography, Indicator, Observation

router = APIRouter(tags=["meta"])


@router.get("/health")
def health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    s = get_settings()
    return {
        "status": "ok",
        "database": "ok",
        "fred_api_key_configured": bool(s.fred_api_key),
        "indicators": db.scalar(select(func.count(Indicator.id))),
        "observations": db.scalar(select(func.count(Observation.id))),
    }


@router.get("/sources")
def sources(db: Session = Depends(get_db)):
    rows = db.scalars(select(DataSource).order_by(DataSource.code)).all()
    counts = dict(db.execute(select(Indicator.source_id, func.count()).group_by(Indicator.source_id)).all())
    return [
        {
            "code": r.code, "name": r.name, "organization": r.organization, "homepage_url": r.homepage_url,
            "api_docs_url": r.api_docs_url, "requires_api_key": r.requires_api_key,
            "integration_status": r.integration_status.value, "notes": r.notes, "indicators": counts.get(r.id, 0),
        }
        for r in rows
    ]


@router.get("/geographies")
def geographies(db: Session = Depends(get_db)):
    return [
        {"code": g.code, "name": g.name, "level": g.level, "parent_code": g.parent_code, "currency_code": g.currency_code}
        for g in db.scalars(select(Geography).order_by(Geography.level, Geography.name))
    ]


@router.get("/navigation")
def navigation():
    d = load_dashboards()
    return [
        {"slug": x["slug"], "title": x["title"], "short_title": x["short_title"], "purpose": x["purpose"]}
        for x in d["dashboards"]
    ]


@router.get("/reference/periods")
def periods():
    return list_periods()


@router.get("/reference/transforms")
def transforms():
    return [{"id": k, "label": v} for k, v in TRANSFORMS.items()]
