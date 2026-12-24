"""goal.scorer_listed_name: the scorer as the source wrote it

Revision ID: b8d0e2f4a6c9
Revises: a7b9c1d3e5f8
Create Date: 2026-12-24 18:00:00.000000

(link-scorers-by-name, design D5)
"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b8d0e2f4a6c9'
down_revision: Union[str, Sequence[str], None] = 'a7b9c1d3e5f8'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("goal", sa.Column("scorer_listed_name", sa.String(length=128), nullable=True))
    # Goals without a player still carry what their source wrote; the rest get it at their next sync.
    op.execute("UPDATE goal SET scorer_listed_name = scorer_name WHERE scorer_player_id IS NULL")


def downgrade() -> None:
    """Downgrade schema."""
    # Goals linked by name keep their person; the old sync relinks them by squad at their next sync.
    op.drop_column("goal", "scorer_listed_name")
