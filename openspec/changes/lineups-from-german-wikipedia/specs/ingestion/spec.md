## ADDED Requirements

### Requirement: Line-up pages

A season MAY pin, as `lineups_wikipedia`, the German Wikipedia pages holding its matches' `{{Fußball Gruppenspiel}}` templates, each page at a revision, and MAY mark its cards `partial` there. Sync SHALL read them through the revision store, never live.

#### Scenario: Pinned pages

- **GIVEN** Euro 2016 with `lineups_wikipedia` pinning its German group and knockout pages
- **WHEN** it is synced twice, with German Wikipedia edited in between
- **THEN** both syncs store the same line-ups

### Requirement: Line-up pages tool

`just lineup-pages` SHALL find a season's German article through Wikidata's sitelink of its English article. It SHALL pin that article and its sub-pages that hold a template, and print the block, or with `--write` insert it into the season's seed. A season whose pages hold no template SHALL be skipped.

#### Scenario: Pinning a season

- **GIVEN** Euro 2016, whose English article `UEFA Euro 2016` links to `Fußball-Europameisterschaft 2016`
- **WHEN** `just lineup-pages Q260858 2016 --write` runs
- **THEN** the season's seed gains `lineups_wikipedia` with that article's group and knockout sub-pages, each at its current revision and with `wiki: de`

#### Scenario: Pages without templates

- **GIVEN** Copa América 1949, whose German article holds no match template
- **WHEN** `just lineup-pages` runs for the Copa América
- **THEN** the season is skipped and the seed is unchanged

### Requirement: Line-up template pairing

Each template SHALL pair with the one played match of the season within a day of its date for which at least 6 starters of each side are players of that team's squad, by their articles' Wikidata items or else by their names under the event player resolution rules. Sides SHALL be tried as written and swapped; the candidate with the most such starters wins, and a tie pairs none.

#### Scenario: Neutral venue, sides swapped

- **GIVEN** a stored match Portugal v France and a template on the same day listing France first
- **WHEN** the season is synced
- **THEN** the template pairs with the match, France's line-up as the away side's

#### Scenario: Players without a German article

- **GIVEN** a Copa América 2004 template whose Venezuela starters link only 3 articles with an item, and whose names match 9 players of Venezuela's squad
- **WHEN** the season is synced
- **THEN** the template pairs with that day's Venezuela match

#### Scenario: Tie

- **GIVEN** a template whose starters fit two of the day's matches equally
- **WHEN** the season is synced
- **THEN** the template pairs with neither

### Requirement: Unpaired and repeated templates

A match SHALL take only the first template that pairs with it, in pin order. A template that pairs with no match SHALL be logged and skipped, and the sync goes on.

#### Scenario: A match repeated on two pages

- **GIVEN** a final whose template is on the main article and on the knockout sub-page
- **WHEN** the season is synced
- **THEN** the final takes the template of the page pinned first, once

#### Scenario: Template for a match not stored

- **GIVEN** a template whose players fit no stored match
- **WHEN** the season is synced
- **THEN** the sync logs it and goes on
