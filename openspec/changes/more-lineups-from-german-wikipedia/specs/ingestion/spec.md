## MODIFIED Requirements

### Requirement: Line-up pages tool

`just lineup-pages` SHALL find a season's German article through Wikidata's sitelink of its English article. It SHALL pin that article and its sub-pages that hold a template, leaving out sub-pages under a `/Qualifikation` segment, and print the block, or with `--write` insert it into the season's seed. A season whose pages hold no template SHALL be skipped.

#### Scenario: Pinning a season

- **GIVEN** Euro 2016, whose English article `UEFA Euro 2016` links to `Fußball-Europameisterschaft 2016`
- **WHEN** `just lineup-pages Q260858 2016 --write` runs
- **THEN** the season's seed gains `lineups_wikipedia` with that article's group and knockout sub-pages, each at its current revision and with `wiki: de`

#### Scenario: Pages without templates

- **GIVEN** Copa América 1949, whose German article holds no match template
- **WHEN** `just lineup-pages` runs for the Copa América
- **THEN** the season is skipped and the seed is unchanged

#### Scenario: Qualification sub-pages

- **GIVEN** AFCON 2021, whose German article `Afrika-Cup 2022` has the sub-page `Afrika-Cup 2022/Qualifikation/Erste Runde` with templates
- **WHEN** `just lineup-pages Q83145 2021` runs
- **THEN** the block pins `Afrika-Cup 2022` and not the qualification sub-page

### Requirement: Line-up template pairing

A template whose two clubs' articles (`HEIM NAME`, `GAST NAME`) name, by their Wikidata items, the two teams of exactly one played match of the season within a day of its date SHALL pair with that match, in either orientation; a seeded team's `reference_wikidata` count as its own. Otherwise each template SHALL pair with the one played match of the season within a day of its date for which at least 6 starters of each side are players of that team's squad, by their articles' Wikidata items or else by their names under the event player resolution rules. Sides SHALL be tried as written and swapped; the candidate with the most such starters wins, and a tie pairs none.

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

#### Scenario: A final paired by its clubs

- **GIVEN** Champions League 2018-19, without squads, and a template of 1 June 2019 naming `Tottenham Hotspur` and `FC Liverpool`, whose items are the seeded teams of that day's final
- **WHEN** the season is synced
- **THEN** the template pairs with the final

### Requirement: Unpaired and repeated templates

A match SHALL take only the first template that pairs with it, in pin order. A template that pairs with no match SHALL be skipped and the sync goes on; it SHALL be logged as a warning when its date falls within a day of the season's matches, and at debug level otherwise, as on a list page holding every edition's final.

#### Scenario: A match repeated on two pages

- **GIVEN** a final whose template is on the main article and on the knockout sub-page
- **WHEN** the season is synced
- **THEN** the final takes the template of the page pinned first, once

#### Scenario: Template for a match not stored

- **GIVEN** a template whose players fit no stored match, dated within the season's days
- **WHEN** the season is synced
- **THEN** the sync logs a warning and goes on

#### Scenario: Another season's template on a list page

- **GIVEN** UEFA Super Cup 2019, pinning `Liste der UEFA-Super-Cup-Spiele`, which holds every edition's template
- **WHEN** the season is synced
- **THEN** the 2019 template pairs with the 2019 match, and the others are logged at debug level only

## ADDED Requirements

### Requirement: Squads from line-up templates

A season with line-up pages and no squads source SHALL take its squads from its paired templates: those pairing by their teams, then those whose starters are players of the first ones, by their articles' Wikidata items or else by their names. Each paired side's starters and substitutes who came on SHALL be entries of that match's team, listed under the name the template writes, with the article's title (without a trailing disambiguation in brackets) as their Wikipedia name and the article's Wikidata item. Two players of one side with one written name SHALL be listed under their article titles. Card names SHALL add no entries.

#### Scenario: A final's players

- **GIVEN** Champions League 2018-19's final template, with `[[Son Heung-min|Heung-Min Son]]` among Tottenham's starters
- **WHEN** the season is synced
- **THEN** Tottenham's 2018-19 Champions League squad has an entry `Heung-Min Son` with the item of `Son Heung-min`
- **AND** the identity pass joins it to the person other seasons hold with that item

#### Scenario: A player without an article

- **GIVEN** a final template whose starter has no link
- **WHEN** the season is synced
- **THEN** the team's squad has an entry under the written name, without an item
