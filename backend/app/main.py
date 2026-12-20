"""FastAPI application entry point: ``uvicorn app.main:app``."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import admin, dashboards, decisions, indicators, locations, meta, quality, watchlists, world
from app.config import get_settings
from app.logging_setup import configure_logging

configure_logging()

app = FastAPI(
    title="Financial & Economic Intelligence Platform API",
    version="0.1.0",
    description="Data, analytics and audit trail for the six FIP dashboards. All values carry source metadata.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_methods=["*"],
    allow_headers=["*"],
)
for r in (meta, indicators, dashboards, decisions, locations, world, quality, watchlists, admin):
    app.include_router(r.router, prefix="/api/v1")
