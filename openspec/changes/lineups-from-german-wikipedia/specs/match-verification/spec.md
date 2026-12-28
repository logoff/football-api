## MODIFIED Requirements

### Requirement: Events status per match

Each stored match paired with a match box SHALL get an events status, separate from its result status: `VERIFIED` (the stored events and the table agree), `MISMATCH` (they differ), `UNCONFIRMED` (only the stored match has events) or `SOURCE_BEHIND` (only the table exists). A match with neither gets no events status, nor does a match with no paired box, nor a match of a season whose `lineups` coverage is `none`. A season with `partial` line-ups is checked like one with `full`. A side with players who came on but no stored substitutions SHALL have its line-up roles compared, not its substitution minutes. In a season whose `cards` coverage is `partial`, only the cards stored SHALL be compared: a card the table lists for a player with none stored is no difference.

#### Scenario: Everything agrees

- **GIVEN** a stored match whose starters, substitutes, substitutions and cards all agree with its table
- **WHEN** verification runs
- **THEN** the match's events status is `VERIFIED`

#### Scenario: Missing dismissal

- **GIVEN** stored events for Serbia v Ghana (2010) with Luković booked at 73', and a table with Luković booked at 54' and sent off for a second yellow at 74'
- **WHEN** verification runs
- **THEN** the match's events status is `MISMATCH`
- **AND** the stored events are unchanged

#### Scenario: Box without a table

- **GIVEN** a stored 2010 Club World Cup semi-final with events, whose box has no line-up table
- **WHEN** verification runs
- **THEN** the match's events status is `UNCONFIRMED`

#### Scenario: Season that records no line-ups

- **GIVEN** Copa América 2016, whose stored matches have no line-ups, and Wikipedia line-up tables for its matches
- **WHEN** verification runs
- **THEN** no match gets an events status

#### Scenario: Line-ups from German Wikipedia

- **GIVEN** UEFA Euro 2024, whose stored line-ups come from German Wikipedia, and English Wikipedia's line-up tables for its matches
- **WHEN** verification runs
- **THEN** each paired match gets an events status

#### Scenario: Substitutions not stored

- **GIVEN** Copa América 2019's Argentina v Chile, whose template doesn't say who replaced whom, and a table with Dybala off at 66'
- **WHEN** verification runs
- **THEN** no difference is reported for Dybala's substitution

#### Scenario: League match

- **WHEN** verification runs for Premier League 2025-26, whose stored matches have events
- **THEN** no match gets an events status

### Requirement: Seasons sourced from the reference are not verified

A season whose source is Wikipedia SHALL NOT be verified against Wikipedia's results or goals, and its matches SHALL get no result or goals status. The seed load SHALL fail for such a season if it also names a verification article. A Wikipedia season whose events come from another wiki's pages (`lineups_wikipedia`) SHALL have its events compared with the line-up tables of its own pinned pages, each paired match getting an events status.

#### Scenario: Wikipedia season

- **GIVEN** European Cup 1975-76, sourced from Wikipedia
- **WHEN** verification runs for the Champions League
- **THEN** no 1975-76 match gets a status, and 2011-12 onwards are verified as before

#### Scenario: Seed names both

- **GIVEN** a season seeded with `wikipedia_source` and `wikipedia`
- **WHEN** the seeds load
- **THEN** the load fails, naming the season

#### Scenario: Wikipedia season with German line-ups

- **GIVEN** Copa América 2015, sourced from English Wikipedia, with line-ups from German Wikipedia
- **WHEN** verification runs for the Copa América
- **THEN** each of its matches paired with a box of its pinned pages gets an events status, compared with that box's line-up table
- **AND** none gets a result or goals status
