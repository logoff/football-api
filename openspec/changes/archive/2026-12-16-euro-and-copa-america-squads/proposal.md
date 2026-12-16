# Proposal

## Why

Only Euro 2021 and 2024 and Copa América 2021 and 2024 have squads, because only they have openfootball squad files. The 15 earlier Euros and the 46 earlier Copa Américas have none. So their goals link to no player, and players like Pelé or Van Basten lack their Copa América or Euro squads. Wikipedia has a squads article for every one of those editions, and wikipedia-squads-and-coaches already reads those articles. Today they only annotate squad files.

A spike on 2026-12-16 read the 61 articles at their current revisions:

- **Every article parses:** about 10,800 rows in 61 × 3–24 sections, and 509 coaches.
- **Euro:** every row has a position, a date of birth and a linked article. 120 rows of the early editions have no shirt number.
- **Copa América:** from 1975 nearly every row has a date of birth and a link. Up to 1967, many rows have no shirt number, about 740 have no date of birth, and about 1,030 have no linked article.
- **Section headings name the teams.** They use the teams' names or spellings (`West Germany` is Germany's), with three exceptions. Euro 1992's article keeps the squad of Yugoslavia, expelled before the tournament. Euro 2000 calls Serbia and Montenegro `FR Yugoslavia`. The 2001 Copa América article keeps Argentina and Canada, which withdrew.
- **Coach lines that name nobody:** early Copa América articles write `Head Coach: n/i` (no information) or `n/a`, which the coach reader splits into the coaches `n` and `i`. Two name a `Federal Technical Committee`.

## What Changes

- **Squads from the article alone:** a new squads style `wikipedia`: no squad files, and the pinned squads article is the source of the season's squads. Each row is a squad entry of the team its section heading names, with the row's name, shirt number, position and date of birth, and the linked article's QID. The section's coaches are read as today.
- **Headings to teams:** a heading resolves to the season's team through its spellings, or else by its name. The seed's `sections` maps a heading to a team's QID, or to null for a squad the season leaves out. A heading that names no team of the season fails the season.
- **Coach lines naming nobody:** `n/i`, `n/a`, `unknown`, `none`, a dash or `?` give no coach, and neither does a committee.
- **Seeds:** the 61 editions pinned to their squads articles, the titles they link added to `seeds/wikipedia_qids.yaml`, and two `names` overrides for Euro 1988 scorers (`M.Laudrup`, `R.Koeman`).
- A season sourced from Wikipedia may now have squads, when they come from Wikipedia too.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: squads read from a squads article alone; coach lines that name nobody.
- `catalog`: players also come from squads articles; player coverage for every Euro and Copa América.

## Impact

- **Code:** `ingestion/seeds.py` (style, `sections`, validation), `sync.py` (reading squads from the article, heading to team), `ingestion/wikipedia_squads.py` (coach lines), with tests.
- **Seeds:** `competitions.yaml`, `wikipedia_qids.yaml` (about 3,900 titles), `players.yaml`.
- **Data:** about 10,800 squad entries and 509 coaching entries. People go from about 13,000 to about 17,600, since many merge with their World Cup entries by QID. Euro goals that link a player go to 339 of 342, and Copa América's to 135 of 135.
- **Docs:** README (coverage, player links, a known gap) and the `openspec/config.yaml` context.
