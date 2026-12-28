"""coverage and card_coverage: `partial`; match: events_source (lineups-from-german-wikipedia)

Revision ID: f2b4c6d8e0a1
Revises: e1a3b5c7d9f2
Create Date: 2026-12-28 10:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = 'f2b4c6d8e0a1'
down_revision: Union[str, Sequence[str], None] = 'e1a3b5c7d9f2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

publisher = postgresql.ENUM('openfootball', 'Wikipedia', name='publisher', create_type=False)


def upgrade() -> None:
    op.execute("ALTER TYPE coverage ADD VALUE IF NOT EXISTS 'partial'")
    op.execute("ALTER TYPE card_coverage ADD VALUE IF NOT EXISTS 'partial'")
    op.add_column('match', sa.Column('events_source', publisher, nullable=True))


def _rebuild(type_name: str, values: str, columns: list[str]) -> None:
    """Postgres can't drop an enum value: rebuild the type without it."""
    op.execute(f"ALTER TYPE {type_name} RENAME TO {type_name}_old")
    op.execute(f"CREATE TYPE {type_name} AS ENUM ({values})")
    for column in columns:
        op.execute(f"ALTER TABLE season ALTER COLUMN {column} DROP DEFAULT")
        op.execute(f"ALTER TABLE season ALTER COLUMN {column} TYPE {type_name} USING {column}::text::{type_name}")
        op.execute(f"ALTER TABLE season ALTER COLUMN {column} SET DEFAULT 'none'")
    op.execute(f"DROP TYPE {type_name}_old")


def downgrade() -> None:
    op.drop_column('match', 'events_source')
    # A season with only some line-ups goes back to `none`; the next sync on this version agrees.
    for column in ('lineups_coverage', 'substitutions_coverage', 'cards_coverage'):
        op.execute(f"UPDATE season SET {column} = 'none' WHERE {column} = 'partial'")
    _rebuild('coverage', "'full', 'none'", ['lineups_coverage', 'substitutions_coverage'])
    _rebuild('card_coverage', "'full', 'dismissals', 'none'", ['cards_coverage'])
