set dotenv-load := true

# List recipes
default:
    @just --list

# Install dependencies into .venv
install:
    uv sync

# Start the stack (api + postgres) in the background
up:
    docker compose up -d --build --wait

# Stop the stack
down:
    docker compose down

# Follow container logs
logs:
    docker compose logs -f

# Apply database migrations
migrate:
    uv run alembic upgrade head

# Pull sources and reconcile them into the database
sync: migrate
    uv run python -m football_api.sync

# Sync one competition by Wikidata QID, e.g. `just sync-competition Q324867 --verify`
sync-competition qid *flags: migrate
    uv run python -m football_api.sync --competition {{qid}} {{flags}}

# Open a psql shell on the stack's database
psql:
    docker compose exec postgres psql -U football football

# Run the test suite (needs `just up` for db-marked tests), in parallel: each test makes its own
# database, so workers don't share state. `just test -n 0` runs it in one process.
test *args:
    uv run pytest -n auto {{args}}

# Serve the showcase site on :8001, its demos calling the stack's API on :8000
site:
    @echo "http://localhost:8001/?api=http://localhost:8000"
    python3 -m http.server 8001 --bind 127.0.0.1 --directory site

# Strict type check
typecheck:
    uv run pyright

# Write the GraphQL schema to schema.graphql (commit it; a test checks it matches)
graphql-schema:
    uv run python -c "from football_api.api.graphql.schema import schema; print(schema.as_str())" > schema.graphql

# Print the Wikipedia pins of a season article; with a competition QID and season label, also diff against the seeded pins
wikipedia-pins title *args:
    uv run python -m football_api.wikipedia_pins "{{title}}" {{args}}

# Print the `squads` block pinning a season's club articles, e.g. `just club-season-pins Q9448 2025-26`
club-season-pins qid season:
    uv run python -m football_api.club_season_pins {{qid}} {{season}}

# Pin the Wikipedia pages whose match boxes give an openfootball season's scorers, e.g. `just goal-pages --write`
goal-pages *args:
    uv run python -m football_api.goal_pages {{args}}

# Pin the German Wikipedia pages whose match templates give a season's line-ups, e.g. `just lineup-pages Q260858 --write`
lineup-pages *args:
    uv run python -m football_api.lineup_pages {{args}}

# Compare league seasons read from Wikipedia with a second Wikipedia's grids (seeds/cross_checks.yaml); report only
cross-check *qids:
    uv run python -m football_api.cross_check {{qids}}

# Compare Wikipedia league seasons with the final tables on their own pages; report only
table-check *qids:
    uv run python -m football_api.table_check {{qids}}

# Add to seeds/wikipedia_qids.yaml the titles the pinned Wikipedia revisions link and it lacks, with their current QIDs
wikipedia-qids:
    uv run python -m football_api.wikipedia_qids

# Add to seeds/wikidata_names.yaml the names of items squad rows could match only by them (needs a local sync)
wikidata-names:
    uv run python -m football_api.wikidata_names
