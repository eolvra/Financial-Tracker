"""Widen indicators.source_series_id for Phase 2 series specs (Treasury, BEA, Census, FHFA).

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("indicators", "source_series_id", type_=sa.String(500), existing_type=sa.String(100))


def downgrade() -> None:
    op.alter_column("indicators", "source_series_id", type_=sa.String(100), existing_type=sa.String(500))
