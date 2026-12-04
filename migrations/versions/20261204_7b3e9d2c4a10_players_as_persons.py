"""players as persons: `player` becomes `person`, squad entries carry the per-squad fields

Revision ID: 7b3e9d2c4a10
Revises: 6a2d4c8e1f30
Create Date: 2026-12-04 12:00:00.000000

Nothing is merged here: the identity pass of the next sync groups the entries into people
(players-as-persons, design D2).
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7b3e9d2c4a10'
down_revision: Union[str, Sequence[str], None] = '6a2d4c8e1f30'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Foreign keys that point at the player table: (table, column).
REFERENCES = [
    ('card', 'player_id'),
    ('goal', 'scorer_player_id'),
    ('lineup_entry', 'player_id'),
    ('player_team_season', 'player_id'),
    ('substitution', 'player_off_id'),
    ('substitution', 'player_on_id'),
]

ENTRY_COLUMNS = [
    sa.Column('listed_name', sa.String(128)),
    sa.Column('given_name', sa.String(128)),
    sa.Column('family_name', sa.String(128)),
    sa.Column('birth_year', sa.SmallInteger()),
    sa.Column('dob', sa.Date()),
    sa.Column('position', sa.String(8)),
    sa.Column('nationality', sa.String(6)),
]


def upgrade() -> None:
    """Upgrade schema."""
    op.rename_table('player', 'person')
    op.execute('ALTER TABLE person RENAME CONSTRAINT pk_player TO pk_person')
    for table, column in REFERENCES:
        op.execute(f'ALTER TABLE {table} RENAME CONSTRAINT fk_{table}_{column}_player TO fk_{table}_{column}_person')

    for column in ENTRY_COLUMNS:
        op.add_column('player_team_season', column)
    op.execute(
        """
        UPDATE player_team_season e
        SET listed_name = p.display_name, given_name = p.given_name, family_name = p.family_name,
            birth_year = p.birth_year, dob = p.dob, position = p.position, nationality = p.nationality
        FROM person p WHERE p.id = e.player_id
        """
    )
    op.alter_column('player_team_season', 'listed_name', nullable=False)
    op.drop_constraint('uq_player_team_season_team_id_season_id_player_id', 'player_team_season', type_='unique')
    op.drop_constraint('pk_player_team_season', 'player_team_season', type_='primary')
    op.create_primary_key('pk_player_team_season', 'player_team_season', ['team_id', 'season_id', 'listed_name'])
    # A person is in at most one squad per season; deferred, as the identity pass moves entries in bulk.
    op.create_unique_constraint(
        'uq_player_team_season_player_id_season_id',
        'player_team_season',
        ['player_id', 'season_id'],
        deferrable=True,
        initially='DEFERRED',
    )
    op.create_index('ix_player_team_season_player_id', 'player_team_season', ['player_id'])

    op.create_table(
        'person_alias',
        sa.Column('alias_id', sa.Uuid(), nullable=False),
        sa.Column('person_id', sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(['person_id'], ['person.id'], name='fk_person_alias_person_id_person'),
        sa.PrimaryKeyConstraint('alias_id', name='pk_person_alias'),
    )
    op.create_index('ix_person_alias_person_id', 'person_alias', ['person_id'])


def downgrade() -> None:
    """Downgrade schema. Merged people stay merged: their old rows are gone."""
    op.drop_index('ix_person_alias_person_id', table_name='person_alias')
    op.drop_table('person_alias')
    op.drop_index('ix_player_team_season_player_id', table_name='player_team_season')
    op.drop_constraint('uq_player_team_season_player_id_season_id', 'player_team_season', type_='unique')
    op.drop_constraint('pk_player_team_season', 'player_team_season', type_='primary')
    op.create_primary_key('pk_player_team_season', 'player_team_season', ['player_id', 'team_id', 'season_id'])
    op.create_unique_constraint(
        'uq_player_team_season_team_id_season_id_player_id', 'player_team_season', ['team_id', 'season_id', 'player_id']
    )
    for column in reversed(ENTRY_COLUMNS):
        op.drop_column('player_team_season', column.name)
    for table, column in REFERENCES:
        op.execute(f'ALTER TABLE {table} RENAME CONSTRAINT fk_{table}_{column}_person TO fk_{table}_{column}_player')
    op.execute('ALTER TABLE person RENAME CONSTRAINT pk_person TO pk_player')
    op.rename_table('person', 'player')
