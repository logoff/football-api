# Proposal

## Why

A player record today is one line of one squad file: its natural key is `(team, season, display_name)`. So the same person is a new player for every tournament they play. Lionel Messi is one record at the Copa América, others at each World Cup, and more at the Club World Cup. Luka Modric (World Cup, no accents) and Luka Modrić (Euro) are separate records. A client can't ask "every tournament this player played" or count a player's goals across competitions.

Measured on the synced database on 2026-12-04:

- **18,287 player records.** Records with the same accent-folded name and birth year, and no conflicting date of birth, make **12,797 people**. 1,255 of them played in more than one competition, and 251 appear under more than one spelling (mostly accents).
- **The date of birth tells homonyms apart.** For 9 name-and-year groups the dates differ, and they are different people: Alex (1982), Danilo (1991), Renan (1985), Fernandinho (1985).
- **Nationality belongs to the squad, not the person.** Puskás played for Hungary and Spain, Altafini for Brazil and Italy, Monti for Argentina and Italy.
- **The same date of birth and surname isn't enough.** It catches twins (René and Willy van de Kerkhof, Zlatko and Zoran Vujović) and coincidences.
- **Euro and Copa América squad files give only the birth year.** Matching them to a World Cup record needs the name, the year and the nationality. With today's data no such match is ambiguous.

## What Changes

- **A player is a person.** One player record stands for everyone the rule below finds to be the same person, across teams, seasons and competitions. Squad membership (`player_team_season`) becomes a **squad entry** carrying what is true per squad: the name as that squad file writes it, shirt number, position and nationality.
- **The identity rule.** Two squad entries are the same person when their names match case-, accent- and punctuation-insensitively, they have the same birth year, and either both dates of birth are known and equal, or one is unknown and the nationalities are equal. An entry whose match isn't unique stays a person of its own. The rule runs over all squad entries after every sync, so the result doesn't depend on which competition synced first.
- **Overrides in the seed.** `seeds/players.yaml` can join entries the rule misses (Willi and Willibald Schmaus) and split entries it wrongly joins. Each override comes with a source.
- **Which name shows.** A person's `display_name` is the spelling with diacritics when their squads disagree only in accents (Luka Modrić), and otherwise the spelling of their most recent squad. `given_name` and `family_name` come from a squad that marks the surname, as today.
- **BREAKING: merged UUIDs.** A merged person keeps one of the UUIDs its records had: the oldest. The others become aliases, so `GET /v1/players/{old}` and GraphQL `player(id: old)` still return the person, but under the surviving `id`.
- **BREAKING: `nationality` and `position` on a player.** Both now come from the person's most recent squad. Every squad's own values are in the new `squads` list.
- **API: a player's squads.** `GET /v1/players/{id}?expand=squads` and GraphQL `Player.squads` list each team-season with shirt number, position, nationality and the name as listed. Listings filtered by team and season or by competition return each person once.
- **A person, ready for coaches.** Many players later coach, and coaches will be added in a later change. So in storage the identity belongs to a `person`, and playing is one role (the squad entries). A future coaching role will join the same identity pass, and a coach who was a player keeps that player's UUID. The API still calls it `Player`.
- **Events unchanged.** Scorers, line-ups, substitutions and cards still resolve against their team-season's squad names, and now point at the person.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `catalog`: the player catalog holds people, with squad entries, a squads list and aliases for merged UUIDs.
- `ingestion`: the players' natural key and the identity pass after sync, with the `seeds/players.yaml` overrides.
- `graphql-api`: a player links to its squads.

## Impact

- **Schema:** a migration moves shirt number, position, nationality and the listed name to `player_team_season`, renames `player` to `person` and adds a `person_alias` table. The first sync after it merges the existing records.
- **Code:** squad ingestion in `sync.py`, a new identity pass, the `players.yaml` seed loader, REST schemas and `v1.py`, GraphQL types and loaders, `schema.graphql`.
- **Clients:** a player UUID they kept may now answer with another `id`. `nationality` and `position` may change for players who played for more than one country or in more than one position.
- **Docs:** README (players and known gaps: "Players are per team-season" goes away).
