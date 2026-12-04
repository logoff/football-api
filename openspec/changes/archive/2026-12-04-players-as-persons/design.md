# Design

## Context

See proposal.md for why. The current shape:

- `player` holds the person-like fields (`display_name`, names, `birth_year`, `dob`, `nationality`, `position`). `player_team_season` holds `(player_id, team_id, season_id, shirt_number)`.
- `sync_squads` (`sync.py`) creates one `player` per squad line. It reuses a row by `(team_id, display_name)` within the season, or by the `external_ref` key `{file}#{team}#{name}`, so a listing whose spelling moves to another team keeps its UUID.
- `nationality` is set only for national teams (the team's country). All 4,148 club squad entries have a null nationality, although the `more` format writes a FIFA code after the name (`(ITA)`). `tools/propose_teams.py` already has a FIFA-to-ISO table.
- Goals, line-up entries, substitutions and cards reference `player.id` and are resolved against the team-season's squad (`ctx.squads`).
- Sync can be scoped to one competition, and unchanged seasons are skipped.

## Goals / Non-Goals

**Goals:**

- The grouping is a function of all squad entries and `seeds/players.yaml` only, never of sync order or scope.
- UUIDs stay stable: a person who is already merged keeps their UUID across syncs, and no UUID a client may hold stops answering.
- Event resolution stays per team-season, unchanged.

**Non-Goals:**

- Wikidata QIDs for players. A later change can add them as `external_ref` rows and as a stronger key, but no source gives them today.
- Restoring accents in the source names of goals and events (the next change, scorers and accents).
- Players outside squad files (scorers and line-ups that resolve to no squad entry stay names).
- Coaches. No source in use lists them (no openfootball squad or `-full` file has a coach line), but they will come later, and many coaches are former players. Decision 7 keeps the model ready for them.

## Decisions

### 1. Squad entries carry the per-squad fields

`player_team_season` gains `listed_name`, `given_name`, `family_name`, `birth_year`, `dob`, `position` and `nationality`: everything its squad line says. The identity pass regroups from these on every run, so they can't live only on the person, where a merge would lose a squad's own values. Its key becomes `(team_id, season_id, listed_name)`, with `player_id` an ordinary foreign key and a deferred unique `(player_id, season_id)` (a person is in one squad per season). The person keeps `display_name`, the names, `birth_year`, `dob`, `nationality` and `position` as values derived from the entries. Storing them avoids a join on every listing.

*Alternative:* a separate `squad_entry` table, dropping `player_team_season`. That's the same thing under a new name, and it would touch more queries.

### 2. Squad sync writes entries, and an identity pass assigns people

`sync_squads` upserts the season's entries by `(team, season, listed_name)`. The `external_ref` key keeps the re-scoped spelling case working: the entry follows its listing to the new team. A new entry gets a provisional player of its own. Entries the source no longer lists are deleted.

Then `assign_people` (new module `football_api/people.py`) runs once at the end of every sync, after all seasons and before verification:

1. Load every squad entry (about 18k rows: listed name, birth year, dob, nationality, team-season, current `player_id`).
1. Group them with the rule. The key is `(fold(name), birth_year)`, where `fold` is NFKD, accents stripped, lower case, and punctuation turned into spaces. Within a key, entries with a dob group by dob. An entry without a dob joins the single group that has an entry with its nationality: none means a group of its own, and more than one means a group of its own too. Then apply `seeds/players.yaml`: the entries of a `distinct` override are kept out of the rule and form a person of their own, and `same` unions the groups holding its entries. A group never holds two entries of one season: the rule keeps such an entry apart, and a `same` override that would do it is an error.
1. Give each group a UUID: the one most of its entries point at now, the oldest uuidv7 on a tie, and a new row if none. A UUID claimed by two groups goes to the larger one, and the other gets the next candidate.
1. Repoint entries, goals, line-up entries, substitutions, cards and `external_ref` rows. For each player row left without entries, insert `person_alias(alias_id, person_id)` pointing at the group that took most of its entries, and delete the row. Aliases already pointing at a deleted row are re-pointed (chains are flattened).
1. Recompute the derived fields on every player: `display_name` (step 6), names from the entry whose spelling is shown, `dob` and `birth_year`, and `nationality` and `position` from the latest entry (by season start, then label).
1. `display_name`: if all spellings fold equal, use the one with the most non-ASCII letters, and on a tie the latest. Otherwise use the latest.

Only changed rows are written, so an unchanged run writes nothing and the database stays byte-for-byte identical.

*Alternative:* match each new entry against existing players during `sync_squads`. It's cheaper per season, but the result depends on order. For example, a dob-less Euro entry synced before its World Cup entries would create a person the later entries then can't join consistently. A global pass over 18k rows takes well under a second.

### 3. Club entries get a nationality

The `more` format's `(XXX)` code is mapped to ISO through the FIFA-to-ISO table, moved from `tools/propose_teams.py` into the package (`football_api/ingestion/countries.py`) and used by both. An unknown code fails the sync, as an unknown team spelling does. A line without a code has the club's own country: squad files write the code only for foreign players. Without this, a Club World Cup entry (null nationality) could never join a dob-less Euro or Copa América entry. Home nations (ENG, SCO, WAL, NIR) map to `GB-ENG` and so on, as team countries do.

### 4. Aliases: lookup only

`person_alias` is consulted only by `GET /v1/players/{id}` and GraphQL `player(id:)`, after the primary lookup misses. They answer with the person, whose `id` is the surviving UUID: a 200, not a redirect, since GraphQL can't redirect and REST should mirror it. Filters (`players?…`, event references) take only live UUIDs, and none are stored as aliases.

*Alternative:* a 301 to `/v1/players/{surviving}`. It's more REST-pure, but it breaks parity with GraphQL and needs client redirect handling for no gain in this read-only API.

### 5. API shape

- `PlayerOut` gains `squads: list[PlayerSquadOut] | None`, present with `expand=squads`, in season order: `team` (id, name), `season` (id, label, competition id), `shirt_number`, `position`, `nationality`, `listed_name`.
- `players(team_id, season_id)` lists via the entries. `players(competition_id)` returns `DISTINCT` players.
- GraphQL `Player.squads: [PlayerSquad!]!`, loaded through a DataLoader keyed by player id. `schema.graphql` is regenerated.

### 6. Seed format

```yaml
same:
  - source: "https://en.wikipedia.org/wiki/Willibald_Schmaus"
    entries:
      - {competition: Q19317, season: "1934", team: Q163534, name: "Willi Schmaus"} # Austria
      - {competition: Q19317, season: "1938", team: Q43310, name: "Willibald Schmaus"} # Germany
distinct: []
```

`team` is the team's Wikidata QID, as in `awarded.yaml`, and `name` is the listed name. The seed is validated with pydantic and checked against the competition and team seeds, like the other seeds. An override entry from a season that has no entries in the database (a scoped or fresh database) is skipped, and one missing from a season that has entries fails the sync.

### 7. A person table, with playing as one role

Players become coaches (Zidane, Deschamps, Scaloni), and coaches will be added eventually. So the identity this change builds belongs to the person, not to the player:

- The `player` table is renamed `person`, and `player_alias` is created as `person_alias`. Squad entries (`player_team_season`) are the playing role. A future coaching role (team, season, role) will be a second kind of entry pointing at the same `person`.
- Foreign keys that mean "the person, as a player" keep their names (`player_id` on squad entries, line-up entries and cards, `scorer_player_id`, `player_off_id`/`player_on_id`), so the events code doesn't churn.
- The identity pass groups *person entries*, not squad rows: its input is a list of (listed name, birth year, dob, nationality, team-season, current person). Coaching entries then join the same pass with the same rule and overrides, and a coach who was a player gets that player's UUID. The derived `position` and `nationality` stay specific to the playing role. Later, `nationality` can come from all roles.
- The API keeps `Player`: `/v1/players` lists people with at least one squad entry, by person UUID. A future `/v1/coaches` (or a `Person` with roles) will serve the same UUIDs, so a client can go from a player to their coaching career without a mapping.
- `seeds/players.yaml` names entries by competition, season, team and listed name. A coaching entry will be named the same way, with a `role` key added then.

*Alternative:* keep `player` and add a `coach` table later, with its own identity pass and a link to `player`. That means two identity rules to keep consistent, and a merge between them later anyway.

## Risks / Trade-offs

- [A homonym with the same name and year, one of them without a dob, joins the wrong person] → It requires the same nationality as well, and no case exists today. `distinct` handles future ones. The pass logs at debug level every group it joins across competitions with no dob agreement. On 2026-12-04 these were 768 people, mostly Euro and Copa América squads joining their World Cup entries, and a review of the single-name ones (Pepe, Nacho, Casemiro, Rodri…) found no wrong join.

- \[Spellings that don't fold equal (Willi/Willibald, transliterations like `Pak Seung Zin`) stay separate\] → `same` overrides. The README lists the limitation. Item 6 (scorers and accents) may add more.

- \[Clients holding a merged-away UUID see a different `id`\] → Aliases keep the lookup working. The change log in the README says so.

- [The pass is O(all entries) on every scoped sync] → Fine at 18k entries, and it's still linear if squads grow 10×.

- [UUID choice by majority could move a UUID from person to person between syncs after a source change] → Only when a group's majority changes. Then the alias still resolves the old UUID to whoever now owns most of its entries.

- \[After a split (a source change, or a new `distinct`), the `external_ref` keys of the entries that left a surviving UUID still point at it\] → They only serve to find a re-scoped listing's entry. The next sync of that season moves each key to its entry's person (`point_ref`).

## Migration Plan

1. The Alembic migration adds the entry columns to `player_team_season`, backfilled from `player` (`listed_name = display_name`). It switches the key to `(team_id, season_id, listed_name)`, renames `player` to `person` and creates `person_alias`. Nothing is merged in SQL.
1. The first `just sync` after deploying is a full one, since the code changed. Club entries read their nationality, and the identity pass merges the existing 18,287 records into people and writes the aliases. Run locally on 2026-12-04: 12,732 people, with 5,555 aliases. A second run changed nothing.
1. Rollback: downgrading the migration drops `person_alias` and the new columns, and renames `person` back to `player`. Merged people stay merged, since the old rows are gone. Re-running a sync on the previous code version would then put them back one per squad under new UUIDs. That's acceptable for a solo-operated API, and it's noted in the PR.
