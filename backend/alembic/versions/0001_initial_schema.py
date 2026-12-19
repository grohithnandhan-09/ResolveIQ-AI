"""Initial ResolveIQ AI schema (safe non-destructive create_all baseline).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-19
"""

from typing import Sequence, Union

from alembic import op
from app.database import Base
from app.models import entities  # noqa: F401

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create missing tables safely without dropping or overwriting existing data."""
    bind = op.get_bind()
    Base.metadata.create_all(bind=bind, checkfirst=True)


def downgrade() -> None:
    """No-op downgrade to prevent accidental production data loss."""
    pass
