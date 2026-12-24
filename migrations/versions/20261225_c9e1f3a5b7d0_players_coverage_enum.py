"""season.players_coverage: its own enum, with `appeared`; a person once per team-season

Revision ID: c9e1f3a5b7d0
Revises: b8d0e2f4a6c9
Create Date: 2026-12-25 10:00:00.000000

(club-squads-from-lineups, design D5, D6)
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'c9e1f3a5b7d0'
down_revision: Union[str, Sequence[str], None] = 'b8d0e2f4a6c9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE TYPE players_coverage AS ENUM ('full', 'appeared', 'none')")
    op.execute(
        "ALTER TABLE season ALTER COLUMN players_coverage TYPE players_coverage "
        "USING players_coverage::text::players_coverage"
    )
    # A player moving club mid-season has an entry at each club; the identity pass keeps other
    # seasons to one squad per person.
    op.drop_constraint("uq_player_team_season_player_id_season_id", "player_team_season", type_="unique")
    op.create_unique_constraint(
        "uq_player_team_season_player_id_team_id_season_id", "player_team_season", ["player_id", "team_id", "season_id"],
        deferrable=True, initially="DEFERRED",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint("uq_player_team_season_player_id_team_id_season_id", "player_team_season", type_="unique")
    op.create_unique_constraint(
        "uq_player_team_season_player_id_season_id", "player_team_season", ["player_id", "season_id"],
        deferrable=True, initially="DEFERRED",
    )
    op.execute("UPDATE season SET players_coverage = 'none' WHERE players_coverage = 'appeared'")
    op.execute(
        "ALTER TABLE season ALTER COLUMN players_coverage TYPE coverage USING players_coverage::text::coverage"
    )
    op.execute("DROP TYPE players_coverage")
