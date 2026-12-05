"""add layout column to theatres

Revision ID: 3cfe6186af29
Revises: 136e3179e2f0
Create Date: 2026-12-05 12:22:12.246169

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = '3cfe6186af29'
down_revision: Union[str, Sequence[str], None] = '136e3179e2f0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column(
        "theatres",
        sa.Column(
            "layout",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.create_check_constraint(
        "layout_is_array",
        "theatres",
        "jsonb_typeof(layout) = 'array'",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("layout_is_array", "theatres", type_="check")
    op.drop_column("theatres", "layout")

