## MODIFIED Requirements

### Requirement: Events source

A season in `seeds/competitions.yaml` MAY name an openfootball `-full` text file as `events:`. Lineups, substitutions, cards, referee and attendance SHALL come only from it; matches, scores and goals SHALL keep coming from `file:` (or its JSON mirror). Each events-file match SHALL link to the season's synced match with the same day, home team and away team; linking to none or to several SHALL fail the season's sync, naming the file and line. A season without an events file MAY instead pin German Wikipedia pages as `lineups_wikipedia` (ingestion: Line-up pages); its matches' lineups, substitutions and cards SHALL then come from the templates paired with them (ingestion: Line-up template pairing), and the match SHALL record `Wikipedia` as its events source. A season SHALL NOT name both; the seed load fails if it does.

#### Scenario: League season with a JSON mirror

- **GIVEN** the Premier League 2025-26 season with `file: england/2025-26/1-premierleague.txt`, a current JSON mirror, and `events: england/2025-26/1-premierleague-full.txt`
- **WHEN** it is synced
- **THEN** its matches and goals come from the JSON mirror as before, with the same UUIDs and verification statuses
- **AND** each match has the lineups and cards of the events file

#### Scenario: Events file lists a match that isn't synced

- **GIVEN** an events file that lists a match whose day and teams match no synced match of the season
- **WHEN** the season is synced
- **THEN** the season's sync fails with the events file's path and the match's line number

#### Scenario: Season without an events file

- **WHEN** a client GETs a Champions League match with `?expand=lineups,substitutions,cards`
- **THEN** `lineups.home.entries`, `lineups.away.entries`, `substitutions` and `cards` are empty
- **AND** `coverage.lineups`, `coverage.substitutions` and `coverage.cards` are `none`

#### Scenario: Line-ups from German Wikipedia

- **GIVEN** Euro 2016 with `lineups_wikipedia` pinning `Fußball-Europameisterschaft 2016/Gruppe A`
- **WHEN** it is synced
- **THEN** France v Romania has France's starters from `Hugo Lloris` (line 1, captain) to `Dimitri Payet`, and `Anthony Martial` as a substitute
- **AND** a substitution at minute 77 with `Paul Pogba` off and `Anthony Martial` on

#### Scenario: Both named

- **GIVEN** a season seeded with `events` and `lineups_wikipedia`
- **WHEN** the seeds load
- **THEN** the load fails, naming the season

### Requirement: Substitutions

The system SHALL store each substitution with its side, minute, the player going off and the player coming on, including substitutions of players who themselves came on as substitutes. A substitution SHALL be stored only when its source says who replaced whom, or when a German template gives only minutes and it is the side's only change at that minute. A match with a change that can't be paired that way SHALL store no substitutions, while its line-ups still list every player who came on.

#### Scenario: Chained substitution

- **GIVEN** the fragment `EMAM ASHOUR (14' ZIZO (79' MOHAMED AFSHA))`
- **WHEN** the match is ingested
- **THEN** there is a substitution at minute 14 with `Emam Ashour` off and `Zizo` on
- **AND** a substitution at minute 79 with `Zizo` off and `Mohamed Afsha` on

#### Scenario: Chain in a German template

- **GIVEN** the template fragment `[[Nelson Valdez]] (74. [[Roque Santa Cruz]], 81. [[Oswaldo Martínez]])`
- **WHEN** the match is ingested
- **THEN** there is a substitution at minute 74 with `Nelson Valdez` off and `Roque Santa Cruz` on
- **AND** a substitution at minute 81 with `Roque Santa Cruz` off and `Oswaldo Martínez` on

#### Scenario: Minutes only, one change at the minute

- **GIVEN** a template whose home starter `Gustavo Neffa` has `{{Auswechslung|75}}` and whose home reserve `Eumelio Palacios` has `{{Einwechslung|75}}`, with no other home change at 75
- **WHEN** the match is ingested
- **THEN** there is a substitution at minute 75 with `Gustavo Neffa` off and `Eumelio Palacios` on

#### Scenario: Minutes only, two changes at one minute

- **GIVEN** a template in which two home starters have `{{Auswechslung|82}}` and two home reserves `{{Einwechslung|82}}`
- **WHEN** the match is ingested
- **THEN** the match stores no substitutions
- **AND** both reserves appear in its line-up as `SUBSTITUTE`

### Requirement: Event coverage

Each season SHALL record `lineups`, `substitutions` and `cards` coverage. A season with an events file has each part `full` when the file provides it, and `none` otherwise; a season with neither an events file nor `lineups_wikipedia` has `none`. A season without an events file whose match boxes list sendings-off (ingestion: Box sendings-off) SHALL have `cards` coverage `dismissals`: only players sent off are listed, each with the booking that led to a second yellow. A season with `lineups_wikipedia` counts its played matches that aren't awarded:

- `lineups` is `full` when every one has a line-up, `partial` when only some do, and `none` when none do.
- `substitutions` is `none` when no match stores any. It is `full` when every one has a line-up and none dropped its substitutions, and `partial` otherwise.
- `cards` is `none` when no match stores any. It is `full` when every one has a line-up, no card was left out and the seed doesn't mark the season's cards `partial`; otherwise it is `partial`.

`cards` coverage is its own enum (`full`, `partial`, `dismissals`, `none`); the others take `full`, `partial` and `none`. Season and match responses SHALL include them under `coverage`, next to `scorers`. A match with no cards in a season with `cards: full` had no cards, and one in a season with `cards: dismissals` had no player sent off. The OpenAPI descriptions and the README SHALL state which competitions and seasons have each part.

#### Scenario: Season with starters only

- **WHEN** a client GETs a Club World Cup 2019 match
- **THEN** `coverage.lineups` is `full`, and `coverage.substitutions` and `coverage.cards` are `none`

#### Scenario: Season with every part

- **WHEN** a client GETs a 2025-26 Bundesliga match
- **THEN** `coverage.lineups`, `coverage.substitutions` and `coverage.cards` are `full`

#### Scenario: Season with sendings-off only

- **WHEN** a client GETs a 2015-16 Eredivisie match
- **THEN** `coverage.cards` is `dismissals`, and `coverage.lineups` and `coverage.substitutions` are `none`

#### Scenario: Final tournament only

- **GIVEN** Euro 1976, whose German templates cover its final tournament but not its quarter-finals
- **WHEN** a client GETs the season
- **THEN** `coverage.lineups` is `partial`

#### Scenario: Substitutions that can't all be paired

- **GIVEN** Copa América 2024, whose German templates give minutes only and have two changes of one side at one minute in most matches
- **WHEN** a client GETs the season
- **THEN** `coverage.lineups` is `full` and `coverage.substitutions` is `partial`
