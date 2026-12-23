"""goal.scorer_qid and goal.scorer_article; search_name lists players of goals alone

Revision ID: f6a8b0c2d4e7
Revises: e5f7a9b1c3d6
Create Date: 2026-12-24 10:00:00.000000

(link-box-scorers-by-qid, design D2, D5)
"""
import importlib.util
from pathlib import Path
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'f6a8b0c2d4e7'
down_revision: Union[str, Sequence[str], None] = 'e5f7a9b1c3d6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _previous_view() -> str:
    """The view as e5f7a9b1c3d6 created it, for the downgrade."""
    path = Path(__file__).with_name("20261223_e5f7a9b1c3d6_search_name.py")
    spec = importlib.util.spec_from_file_location("search_name_e5f7a9b1c3d6", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.VIEW


# A player's seasons are their squads' and their goals' matches' together (D5).
VIEW = r"""
CREATE MATERIALIZED VIEW search_name AS
WITH season_years AS (
    SELECT id, extract(year FROM starts_on)::int AS first_year, extract(year FROM ends_on)::int AS last_year FROM season
),
player_season AS (
    SELECT player_id AS person_id, season_id FROM player_team_season
    UNION SELECT g.scorer_player_id, m.season_id FROM goal g JOIN match m ON m.id = g.match_id
        WHERE g.scorer_player_id IS NOT NULL
),
entity AS (
    SELECT 'competition' AS kind, c.id, c.name, c.country,
           count(s.id) AS seasons, min(s.first_year) AS first_year, max(s.last_year) AS last_year
    FROM competition c LEFT JOIN season s0 ON s0.competition_id = c.id LEFT JOIN season_years s ON s.id = s0.id
    GROUP BY c.id
    UNION ALL
    SELECT 'team', t.id, t.name, t.country, count(s.id), min(s.first_year), max(s.last_year)
    FROM team t LEFT JOIN team_season ts ON ts.team_id = t.id LEFT JOIN season_years s ON s.id = ts.season_id
    GROUP BY t.id
    UNION ALL
    SELECT 'player', p.id, p.display_name, p.nationality, count(*), min(s.first_year), max(s.last_year)
    FROM person p JOIN player_season x ON x.person_id = p.id JOIN season_years s ON s.id = x.season_id
    GROUP BY p.id
    UNION ALL
    SELECT 'coach', p.id, p.display_name, p.nationality, count(*), min(s.first_year), max(s.last_year)
    FROM person p JOIN coach_team_season x ON x.person_id = p.id JOIN season_years s ON s.id = x.season_id
    GROUP BY p.id
),
alias AS (
    SELECT 'competition' AS kind, id, name AS matched FROM competition
    UNION SELECT 'team', id, name FROM team
    UNION SELECT 'team', entity_id, regexp_replace(source_id, ' \([A-Z]{3}\)$', '')
        FROM external_ref WHERE entity_type = 'team' AND source = 'openfootball'
    UNION SELECT 'player', p.id, p.display_name FROM person p JOIN player_season x ON x.person_id = p.id
    UNION SELECT 'player', p.id, p.full_name FROM person p JOIN player_season x ON x.person_id = p.id
        WHERE p.full_name IS NOT NULL
    UNION SELECT 'player', player_id, listed_name FROM player_team_season
    UNION SELECT 'player', player_id, wikipedia_name FROM player_team_season WHERE wikipedia_name IS NOT NULL
    UNION SELECT 'coach', p.id, p.display_name FROM person p JOIN coach_team_season x ON x.person_id = p.id
    UNION SELECT 'coach', person_id, listed_name FROM coach_team_season
)
SELECT a.kind, a.id AS entity_id, e.name, a.matched,
       lower(public.unaccent('public.unaccent'::regdictionary, a.matched)) AS folded,
       e.country, e.seasons, e.first_year, e.last_year
FROM alias a JOIN entity e ON e.kind = a.kind AND e.id = a.id
"""

INDEXES = (
    "CREATE UNIQUE INDEX uq_search_name_kind_entity_id_matched ON search_name (kind, entity_id, matched)",
    "CREATE INDEX ix_search_name_folded ON search_name USING gin (folded public.gin_trgm_ops)",
)


def _view(sql: str) -> None:
    op.execute("DROP MATERIALIZED VIEW search_name")
    op.execute(sql)
    for index in INDEXES:
        op.execute(index)


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column("goal", sa.Column("scorer_qid", sa.String(length=16), nullable=True))
    op.add_column("goal", sa.Column("scorer_article", sa.String(length=300), nullable=True))
    op.create_index("ix_goal_scorer_qid", "goal", ["scorer_qid"])
    _view(VIEW)


def downgrade() -> None:
    """Downgrade schema."""
    _view(_previous_view())
    op.drop_index("ix_goal_scorer_qid", table_name="goal")
    op.drop_column("goal", "scorer_article")
    op.drop_column("goal", "scorer_qid")
