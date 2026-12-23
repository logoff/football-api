## ADDED Requirements

### Requirement: Box venues

A box league's match SHALL take as its venue the stadium its box's `stadium` links, identified by the article's Wikidata QID, with the name, city and country `seeds/venues.yaml` gives that QID. A box with an empty `stadium` SHALL have no venue. A stadium that doesn't link, whose article has no QID, or whose QID the venue seed lacks SHALL fail the season.

#### Scenario: Ground under two names

- **GIVEN** Den Haag boxes linking `[[Kyocera Stadion]]` in 2013-14 and `[[Cars Jeans Stadion]]` in 2017-18, both Q720978, and the venue seed giving Q720978 the name `Cars Jeans Stadion` in `Den Haag`
- **WHEN** both seasons are synced
- **THEN** their ADO Den Haag home matches reference one venue, named `Cars Jeans Stadion` in `Den Haag`

#### Scenario: Ground missing from the seed

- **GIVEN** a box linking a stadium whose QID `seeds/venues.yaml` lacks
- **WHEN** the season is read
- **THEN** it fails, naming the stadium and its QID

### Requirement: Box sendings-off

A box league's `{{rode kaart|N|…}}` in a scorer line SHALL be read as `{{sent off}}`: `0` a red card, `2` a yellow and a second yellow, `1` a yellow and a red, each at the minute the template gives it, for that line's player and the box's side. A card whose minute is missing SHALL be left out. A season SHALL keep its boxes' cards only when it keeps their scorers, with `cards` coverage `dismissals`; otherwise it SHALL keep none.

#### Scenario: Second yellow

- **GIVEN** a 2010-11 box whose `goals2` holds `{{rode kaart|2|48|68}} [[Jens Janse|Janse]]`
- **WHEN** the season is synced
- **THEN** the match has an away `YELLOW` card for Jens Janse at 48 and a `SECOND_YELLOW` at 68
- **AND** the season's `cards` coverage is `dismissals`

#### Scenario: Season without scorers

- **GIVEN** the 1956-57 boxes, which don't list every match's scorers
- **WHEN** the season is synced
- **THEN** none of its matches has cards and its `cards` coverage is `none`
