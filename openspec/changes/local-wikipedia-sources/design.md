# Design

## Context

`WikipediaPin` is a title and a revision on English Wikipedia. The revision store caches each pinned revision as `<revision>.html`, `seeds/wikipedia_qids.yaml` maps the titles those revisions link to QIDs, and `source_of` links `https://en.wikipedia.org/w/index.php?oldid=<revision>`. Revision IDs are per wiki, so an `es` revision can share its number with an unrelated `en` one.

League seasons are read from results grids, whose rows and columns link club articles. The Spanish and Portuguese articles also use match lists: one table per matchday, with home, score and away columns, and often date, time and stadium, with the date cell merged over the matches of one day. Their club names are usually plain text.

## Goals / Non-Goals

**Goals:**

- Any Wikipedia language as a pinned source, with the same guarantees as English: a fixed revision, frozen title QIDs, attribution to that revision.
- More Argentine and Brazilian seasons, and dates for those that have none.

**Non-Goals:**

- Readers for every local layout: each league's change adds what its wiki needs.
- Verifying against a local wiki.
- Translating labels: rounds are stored as the source gives them, as today.

## Decisions

### D1. `wiki` on the pin

`WikipediaPin.wiki`, a language code, default `en`. Everything keyed by a revision is keyed by `(wiki, revision)`: the cache path is `<wiki>/<revision>.html` outside English (English keeps its path, so the cache stays valid), and the source URL is `https://<wiki>.wikipedia.org/w/index.php?oldid=<revision>`. One `WikipediaClient` per wiki, made on first use.

- *Alternative:* a full URL on the pin. Rejected: longer seeds for no gain, and the tools that pin revisions take a wiki and a title.

### D2. Title QIDs per wiki

`wikipedia_qids.yaml` keeps English titles as they are and keys other wikis' titles `[es] Title`. `just wikipedia-qids` looks each one up on its own wiki. The prefix is one no title can start with, as MediaWiki forbids `[` in titles: English pages link interwiki titles such as `es:Úbeda Club de Fútbol`, which the map already holds as English entries.

- *Alternative:* one file per wiki. Rejected: the line-by-line loader and its tool work as they are with a prefix.
- *Alternative:* `es:Title`. Rejected: it collides with those interwiki titles.

### D3. Match lists

A league season with `wikipedia_layout: lists` reads every table whose header row names a home column and an away column, in the languages seeded (`Local`/`Visitante`, `Mandante`/`Visitante`). Merged cells are expanded first. A row is a match when its home and away cells differ and a cell between them is a score. The text of a full-width row above the header (`Fecha 7`, `Zona A`) is the round: `Fecha N` or `Rodada N` is matchday N of the league stage, and any other caption fails the season unless the seed's `rounds` maps it, as for boxes. A date column (`Fecha`, `Data`, `Día`) gives the day: `31 de mayo`, its year the season's start year unless the season spans two years and the month is before the first match's month. A time column (`Hora`, `Horário`) gives the kickoff, in the season's `tz`. A date or time that doesn't read fails the season.

- *Alternative:* a parser per wiki. Rejected for now: both wikis use the same layout, only the words differ.

### D4. Names without links

A club cell without a link resolves through the first link on the same revision whose text is exactly the cell's text, its title then mapped to a QID by D2. The season seed's `wikipedia_names: {name: QID}` comes first, for names the page never links (`Gimnasia (LP)`) or links ambiguously. An unresolved name fails the season, naming it. Grids use the same rule for rows that show a name without a link; columns still pair by position.

- *Alternative:* resolve through `teams.yaml` spellings, as openfootball does. Rejected: the page's own links tie a name to an article at that revision, and the seed only covers the gaps.

### D5. Metropolitano seasons

From 1967 to 1985 Argentina crowned two champions a year. A Metropolitano played as one round-robin is a season labelled `<year> Metropolitano`. The Nacionals, with groups and knockouts, are left for later.

### D6. Moving 2014 to 2017-18 to Spanish Wikipedia

The Spanish lists replace the English grids for these four seasons, because they add dates and kickoff times. Before the switch, the two sources' scores are compared match by match. A season where they differ moves only if the difference is explained (the English 2017-18 grid misplaces two cells), and every difference is listed in the PR.

## Risks / Trade-offs

- [A name linked to the wrong club on the page] → the round-robin check (every pair met as often as the format says) and the table check against the article's table catch most of them; the seed overrides.
- [Local articles edited less carefully] → pinned revisions, the table check, and for 2014 to 2017-18 the comparison with English Wikipedia.
- [Year inference for dates without a year] → a season whose dates go backwards fails.

## Migration Plan

The `wiki` default keeps every English pin valid. Any code change makes the next sync a full one, as always. Rollback is reverting the PRs.
