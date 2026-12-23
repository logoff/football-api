"""search_name: every name of a competition, team, player or coach, folded for matching

Revision ID: e5f7a9b1c3d6
Revises: c4e6f8a0b2d4
Create Date: 2026-12-23 18:00:00.000000

(name-search, design D1–D3)
"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'e5f7a9b1c3d6'
down_revision: Union[str, Sequence[str], None] = 'c4e6f8a0b2d4'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# A refresh runs with only pg_catalog on the search path, so every extension object is named with
# its schema, `unaccent`'s dictionary included (D3).
VIEW = r"""
CREATE MATERIALIZED VIEW search_name AS
WITH season_years AS (
    SELECT id, extract(year FROM starts_on)::int AS first_year, extract(year FROM ends_on)::int AS last_year FROM season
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
    FROM person p JOIN player_team_season x ON x.player_id = p.id JOIN season_years s ON s.id = x.season_id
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
    UNION SELECT 'player', p.id, p.display_name FROM person p JOIN player_team_season x ON x.player_id = p.id
    UNION SELECT 'player', p.id, p.full_name FROM person p JOIN player_team_season x ON x.player_id = p.id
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


def upgrade() -> None:
    """Upgrade schema."""
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent WITH SCHEMA public")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm WITH SCHEMA public")
    op.execute(VIEW)
    op.execute("CREATE UNIQUE INDEX uq_search_name_kind_entity_id_matched ON search_name (kind, entity_id, matched)")
    op.execute("CREATE INDEX ix_search_name_folded ON search_name USING gin (folded public.gin_trgm_ops)")


def downgrade() -> None:
    """Downgrade schema. The extensions stay: other objects may use them."""
    op.execute("DROP MATERIALIZED VIEW search_name")
