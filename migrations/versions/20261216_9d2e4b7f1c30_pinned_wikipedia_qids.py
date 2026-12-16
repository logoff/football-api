"""pinned wikipedia qids: the titles each season's pinned revisions linked at its last sync

Revision ID: 9d2e4b7f1c30
Revises: 8c4f1a2d5e60
Create Date: 2026-12-16 12:00:00.000000

Nothing is backfilled: a season without the list is synced on the next run
(pinned-wikipedia-qids, design D3).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '9d2e4b7f1c30'
down_revision: Union[str, Sequence[str], None] = '8c4f1a2d5e60'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('season_check', sa.Column('linked_titles', postgresql.JSONB(astext_type=sa.Text())))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('season_check', 'linked_titles')
