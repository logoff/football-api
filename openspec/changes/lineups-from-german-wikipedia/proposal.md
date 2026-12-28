# Proposal

## Why

The user wants line-ups, substitutions and cards for the Euro and the Copa América. Today all 65 of their seasons have `lineups`, `substitutions` and `cards` coverage `none`.

English Wikipedia's line-up tables, which the events check already reads, cover every Euro match since 1980 and every Copa América match since 1999. But they give only the minute each player came on or went off, not who replaced whom. In 1,044 of their 4,006 substitutions, another change on the same side shares the minute. Matching positions settles only a third of those groups, which would leave about 650 pairings as guesses. The user turned that down ("there will be lots of errors") and asked for a complementary source.

German Wikipedia's match template (`{{Fußball Gruppenspiel}}`) writes each substitution as a pair (`Paul Pogba (77. Anthony Martial)`). It also gives the formation lines, the captain, linked player articles and the cards with their minutes. It does so for every Euro final-tournament match from 1960 to 2024 and every Copa América match of 2004–2015. Its Copa América pages for 1975–2001 and 2019–2024 give only on and off minutes (`{{Auswechslung|82}}`), as English Wikipedia does. Before 1975 they give no line-ups.

## What Changes

- **Line-ups from German Wikipedia.** A season MAY pin the German Wikipedia pages holding its matches' templates (`lineups_wikipedia`). Each template pairs with the stored match whose squads hold its players, within a day of its date. The paired match takes its line-ups (starters by formation line, captain, substitutes who came on), substitutions and cards. Players link to the season's squad entries by their articles' Wikidata items, then by name.
- **No guessed pairings.** A substitution is stored only when the template says who replaced whom, or when its minute is the only one of that side's changes at that minute. A match with any change it can't pair keeps its line-ups and cards, but stores no substitutions.
- **Honest coverage.** `lineups` and `substitutions` coverage gain `partial`: some of the season's played matches have them, not all. `cards` is `full` only when every paired match lists its cards with minutes. A season stays `none` where no template pairs.
- **A tool pins the pages**: `just lineup-pages` finds a season's German pages, records their revisions in the seed and adds the titles they link to `seeds/wikipedia_qids.yaml`.
- **Attribution.** A match with line-ups from Wikipedia carries license `CC-BY-SA-4.0`. Its season's source lists the German pages in `also`, with part `lineups`.
- **Measured against English Wikipedia.** The events check compares the stored events with English Wikipedia's line-up tables. Today it runs for the openfootball seasons that name an English article. It will also run for Wikipedia seasons that store line-ups, against their own pinned English pages, so that the comparison gives an accuracy figure for every season filled.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `match-events`: Events source gains German Wikipedia templates; Substitutions are only stored when paired; Event coverage gains `partial`.
- `ingestion`: new requirements Line-up pages and Line-up template pairing.
- `season-sources`: `also` gains part `lineups`; License on matches covers matches with line-ups from Wikipedia.
- `match-verification`: Events status per match covers Wikipedia seasons with line-ups from another wiki, and seasons with `partial` line-ups.

## Impact

- **Seeds:** `lineups_wikipedia` pins on 32 seasons (17 Euro, 15 Copa América), about 100 German revisions. The player and team articles they link are added to `seeds/wikipedia_qids.yaml` under `de` (several thousand titles).
- **Code:** a parser for `{{Fußball Gruppenspiel}}`, an events step in the season sync, the pinning tool, and the events check for Wikipedia seasons.
- **Database:** `match.events_source` (nullable), and `partial` added to the `coverage` enum. Migration required.
- **API:** additive. `partial` becomes a value of `coverage.lineups` and `coverage.substitutions`, a match's license can change to `CC-BY-SA-4.0`, and `also` gets a new part.
- **Not in scope:** other competitions' German templates; Copa América before 1975; referees and attendance from the templates.
