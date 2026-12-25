"""match: goals_source, where a match's goals came from when not its season's source

Revision ID: e1a3b5c7d9f2
Revises: d0f2a4b6c8e1
Create Date: 2026-12-27 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'e1a3b5c7d9f2'
down_revision: Union[str, Sequence[str], None] = 'd0f2a4b6c8e1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

publisher = postgresql.ENUM('openfootball', 'Wikipedia', name='publisher')


def upgrade() -> None:
    publisher.create(op.get_bind(), checkfirst=True)
    op.add_column('match', sa.Column('goals_source', publisher, nullable=True))


def downgrade() -> None:
    op.drop_column('match', 'goals_source')
    publisher.drop(op.get_bind(), checkfirst=True)
