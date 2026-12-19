from fastapi import APIRouter, BackgroundTasks, Header, HTTPException
from pydantic import BaseModel

from app.config import get_settings
from app.db import session_scope
from app.pipeline.ingest import run_refresh

router = APIRouter(prefix="/admin", tags=["admin"])


class RefreshIn(BaseModel):
    keys: list[str] | None = None
    vintages: bool = False


def _check(token: str | None) -> None:
    expected = get_settings().admin_token
    if not expected:
        raise HTTPException(403, "Admin endpoints are disabled. Set ADMIN_TOKEN in .env to enable them.")
    if token != expected:
        raise HTTPException(401, "Invalid admin token")


def _do_refresh(keys, vintages):
    with session_scope() as s:
        run_refresh(s, keys=keys, vintages=vintages, trigger="api")


@router.post("/refresh", status_code=202)
def refresh(body: RefreshIn, background: BackgroundTasks, x_admin_token: str | None = Header(None)):
    _check(x_admin_token)
    background.add_task(_do_refresh, body.keys, body.vintages)
    return {"status": "started", "keys": body.keys, "vintages": body.vintages}
