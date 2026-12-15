"""wikipedia squads and coaches: squad entries carry what their Wikipedia row says; coaching entries

Revision ID: 8c4f1a2d5e60
Revises: 7b3e9d2c4a10
Create Date: 2026-12-15 12:00:00.000000

Nothing is backfilled: the next sync reads the pinned squads articles and reruns the identity pass
(wikipedia-squads-and-coaches, design D5, D8).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8c4f1a2d5e60'
down_revision: Union[str, Sequence[str], None] = '7b3e9d2c4a10'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

COACH_ROLE = sa.Enum('HEAD_COACH', 'CARETAKER', name='coach_role')


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('player_team_season', sa.Column('wikipedia_name', sa.String(128)))
    op.add_column('player_team_season', sa.Column('wikipedia_dob', sa.Date()))
    op.add_column('player_team_season', sa.Column('wikidata_id', sa.String(16)))
    op.create_table(
        'coach_team_season',
        sa.Column('team_id', sa.Uuid(), nullable=False),
        sa.Column('season_id', sa.Uuid(), nullable=False),
        sa.Column('ordinal', sa.SmallInteger(), nullable=False),
        sa.Column('person_id', sa.Uuid(), nullable=False),
        sa.Column('listed_name', sa.String(128), nullable=False),
        sa.Column('role', COACH_ROLE, nullable=False),
        sa.Column('wikidata_id', sa.String(16)),
        sa.ForeignKeyConstraint(['team_id'], ['team.id'], name='fk_coach_team_season_team_id_team'),
        sa.ForeignKeyConstraint(['season_id'], ['season.id'], name='fk_coach_team_season_season_id_season'),
        sa.ForeignKeyConstraint(['person_id'], ['person.id'], name='fk_coach_team_season_person_id_person'),
        sa.PrimaryKeyConstraint('team_id', 'season_id', 'ordinal', name='pk_coach_team_season'),
    )
    op.create_index('ix_coach_team_season_person_id', 'coach_team_season', ['person_id'])


def downgrade() -> None:
    """Downgrade schema. People merged by QID stay merged."""
    op.drop_index('ix_coach_team_season_person_id', table_name='coach_team_season')
    op.drop_table('coach_team_season')
    COACH_ROLE.drop(op.get_bind(), checkfirst=False)
    op.drop_column('player_team_season', 'wikidata_id')
    op.drop_column('player_team_season', 'wikipedia_dob')
    op.drop_column('player_team_season', 'wikipedia_name')
