"""Geographic panels: indicators.panel_key (one generated indicator per place).

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("indicators", sa.Column("panel_key", sa.String(100), nullable=True))
    op.create_index("ix_indicators_panel_key", "indicators", ["panel_key"])


def downgrade() -> None:
    op.drop_index("ix_indicators_panel_key", table_name="indicators")
    op.drop_column("indicators", "panel_key")
