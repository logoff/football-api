# Design

## Context

See proposal.md for why and the spike's numbers. The current shape:

- Squad files (`squads:` in `seeds/competitions.yaml`) create squad entries (`player_team_season`), keyed `(team_id, season_id, listed_name)`, with shirt number, position, nationality, birth year and date of birth.
- `people.py` groups every entry into people after each sync, with the rule (folded name, birth year, then dob or nationality) and the `seeds/players.yaml` overrides (`same`, `distinct`, `names`). It assigns UUIDs by majority, writes aliases and recomputes derived fields. Its entries are role-agnostic, by design (players-as-persons D7).
- Goals and events resolve against the team-season's listed names (resolve-player-names).
- Wikipedia seasons are pinned to revision IDs, and pinned revisions are cached under `SOURCES_DIR` (ingestion: Pinned revisions are cached). `WikipediaClient` already reads REST HTML and batches action-API queries (`_query`).

Squad article layout, from the spike:

- One `table.wikitable` per team, or two for Club World Cup teams (split columns), under a heading with the team's name. The header row has `No.`, `Pos.`, `Player`, and `Date of birth (age)` for national teams or `Nation` for clubs. Header cells may carry footnote `<sup>`s (2002).
- A row's player cell links the article. The date sits in a `span.bday`. The 1930 rows have no shirt number.
- Above the table, a paragraph `Head coach: …`, `Head coaches: … and …`, `Coach: …` or `Manager: …` links each coach. Foreign coaches have a flag link (the country) before their name.

## Goals / Non-Goals

**Goals:**

- The result stays a function of the pinned revisions and the seeds, never of live Wikipedia, sync order or scope.
- The squad file stays the source of who was in a squad. Wikipedia annotates the entries.
- A coach who was a player is one person.

**Non-Goals:**

- Squad membership from Wikipedia. Rows with no squad entry (late replacements, preliminary lists) are logged, not added.
- Using Wikipedia spellings to resolve goals and events. They keep resolving against `listed_name` and the `names` overrides. A later change can add the Wikipedia name as a second spelling.
- Coaches for seasons without squads (leagues, cups). No source we use lists them.
- Person facts from Wikidata itself (P569, P27, coach dates of birth). Only the QID is read.

## Decisions

### 1. Seed: a pinned squads article per season

```yaml
squads:
  style: more
  files: [worldcup/more/2018_squads.txt]
  wikipedia: {title: "2018 FIFA World Cup squads", revision: 1265432101}
```

`wikipedia` is optional. `just wikipedia-pins --squads "<title>"` prints the block with the current revision, and with `<competition> <season>` it also prints what moving the pin changes (rows matched, names, dates and QIDs that differ), as it does for match boxes.

### 2. Reading the article

`parse_squad_sections(html)` returns one section per heading that has a squad table: the heading text, the coach lines, and the rows (shirt, position, the name as the link text, the linked title, the `bday` date, the `Nation` code). Two tables under one heading are one section. Footnotes are dropped from header cells. A coach line's links skip flag icons, so each coach name keeps its own link.

### 3. Sections to teams, rows to entries

For each section, every one of the season's teams is scored by how many rows match one of its entries (rule below). The section goes to the team with the most matches, if it is unique and covers at least half the section's rows. Each team takes at most one section. A section that doesn't qualify fails the season's squads read, naming the section, since it means the pin or the parser is wrong. The spike had none.

A row matches an entry, strongest first:

1. The folded names are equal, and the shirt numbers or dates of birth agree (or neither side has a shirt number).
1. The dates of birth are equal, and the shirt numbers agree or the names share a folded word.
1. The shirt numbers are equal and the names share a folded word.

Within a team, each row takes the entry it matches most strongly, if that is unique. Rows are taken in article order, and an entry is used once. Rows and entries left over are logged (about 120 and 115 in the World Cup in the spike), and their entries keep only what the squad file says.

*Alternative:* map section headings to teams by name or QID. Headings aren't linked, and they name clubs differently from our team names ("Al-Hilal" vs "Al Hilal"). The row overlap is unambiguous in all 742 sections.

### 4. Titles to QIDs, cached with the revision

A row's linked title becomes a QID through the action API (`redirects`, `prop=pageprops`, `ppprop=wikibase_item`, 50 titles a request). This is live data, so it is resolved once per pinned revision and kept under `SOURCES_DIR` next to the revision's HTML, as `{revision}.qids.json`. A second sync sends no request. Moving the pin resolves again. A title with no QID, or a red link, leaves the row without one. If the resolution can't be fetched, the season's squads read fails as for an unreachable revision, and its stored entries keep their previous annotations.

### 5. What an entry stores

`player_team_season` gains `wikipedia_name`, `wikipedia_dob` and `wikidata_id`, all nullable and written only from the matched row. The entry's own `listed_name`, `dob` and `birth_year` stay as the squad file gives them. The season's sync skip fingerprint includes the squads pin, so moving it re-reads the season.

### 6. Identity: QIDs first

The pass's entries gain `qid` and an effective date of birth (`wikipedia_dob`, or else `dob`). Grouping becomes:

1. Entries with a QID group by QID.
1. Entries without a QID group by today's rule over the effective dates. Each QID group takes part as one candidate holding all its entries, so a dob-less, QID-less Euro entry still joins its World Cup person by name, year and nationality.
1. A rule group never takes in two QID groups. An entry that would join more than one stays its own, as today.
1. The overrides apply last: `distinct` takes entries out even from a QID group, and `same` joins groups even across QIDs. Each is logged with the QIDs involved.

UUIDs, aliases and repointing work as today (majority, oldest on a tie). A split, such as the two Jan Olssons with different QIDs, leaves the current UUID with the group that holds most of its entries, and the other group gets a new one.

### 7. Derived fields

- `display_name`: the `wikipedia_name` of the person's most recent entry that has one. Otherwise today's rule (diacritics when spellings fold equal, else the most recent).
- `given_name` / `family_name`: from the entry whose spelling is shown, as today. When the shown name is a Wikipedia name that doesn't fold equal to that entry's `listed_name`, both are null rather than mismatched.
- `dob` and `birth_year`: the most recent `wikipedia_dob`, or else today's choice. Conflicts between an entry's `dob` and its `wikipedia_dob` are logged.
- `external_ref(wikidata, Q…)`: one per person with a QID, replaced when it changes. A person with entries of two QIDs exists only through a `same` override. Then the most recent entry's QID is used.

### 8. Coaching entries

A new table `coach_team_season(person_id, team_id, season_id, ordinal, listed_name, role, wikidata_id)`, keyed `(team_id, season_id, ordinal)`, with ordinal being the coach's position in the section's line. `role` is `HEAD_COACH`, or `CARETAKER` when the label says so. Coaching entries are written with the squads read and deleted when a section no longer names them.

They feed the identity pass as role-agnostic entries with a QID, no birth year and no nationality. So they join a QID group or stay a person of their own: the name rule never joins them, since names alone are too weak without a date of birth. `seeds/players.yaml` overrides can name a coaching entry with `role: coach`.

A person's `position` and `nationality` stay from the playing role. A coach-only person has neither, and no `dob` unless a later change reads Wikidata.

### 9. API

- REST: `GET /v1/coaches?team_id&season_id&competition_id` and `GET /v1/coaches/{id}` (aliases resolve as for players). A coach is a person with at least one coaching entry, with `id`, `display_name`, `wikidata_id`, `dob`, and `coaching: [{team, season, role, listed_name}]` in season order. `PlayerOut` and `CoachOut` both gain `wikidata_id`. `PlayerSquadOut` gains `wikipedia_name`.
- GraphQL: `coach(id:)`, `coaches(teamId, seasonId, competitionId)`, `Coach.coaching`, `Season.coaches`, `Player.coach` and `Coach.player` (null when the person has no such role). Loaders are batched as for squads. `schema.graphql` is regenerated.
- Coverage: `coaches` carries the same `coverage` field as `players`, complete for the seasons with a squads pin.

## Risks / Trade-offs

- [A wrong row match puts a QID on the wrong entry and merges two people] → Matching needs a shared folded word or an equal date on top of the shirt number. The pass logs every merge that a QID makes and the name rule wouldn't, for review in the data PRs. `distinct` fixes any wrong one.
- [Wikipedia edits move names, dates or QIDs] → Only through a moved pin, and the pins tool shows the diff first.
- [Wikipedia's date of birth is wrong where the source's was right] → Both are kept on the entry, and conflicts are logged. Every conflict sampled in the spike was the source's approximation, but the README notes the choice.
- [Display names change for thousands of players] → Intended, and listed as breaking. `listed_name` on each squad entry keeps the source spelling.
- [Coaches without a link never join a player] → All 794 were linked in the spike. An override handles a future one.

## Migration Plan

1. The Alembic migration adds the three entry columns, the `coach_team_season` table and the role enum. Nothing is backfilled.
1. The seeds gain the 48 pins, in data PRs per competition. Each sync after a PR annotates that competition's entries and reruns the identity pass, which merges and writes aliases as in players-as-persons.
1. Rollback: downgrading drops the columns and the table. People merged by QID stay merged, and a sync on the old code would split them again under new UUIDs, with no alias to the merged one. That's acceptable for this solo-operated API, and the PR says so.
