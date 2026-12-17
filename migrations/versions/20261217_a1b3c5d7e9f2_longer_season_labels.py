"""longer season labels: `1973 Metropolitano` names one of two championships of a year

Revision ID: a1b3c5d7e9f2
Revises: 9d2e4b7f1c30
Create Date: 2026-12-17 12:00:00.000000

(local-wikipedia-sources, design D5)
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a1b3c5d7e9f2'
down_revision: Union[str, Sequence[str], None] = '9d2e4b7f1c30'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.alter_column('season', 'label', type_=sa.String(32), existing_type=sa.String(16), existing_nullable=False)


def downgrade() -> None:
    """Downgrade schema. Fails while a label is longer than 16 characters."""
    op.alter_column('season', 'label', type_=sa.String(16), existing_type=sa.String(32), existing_nullable=False)
