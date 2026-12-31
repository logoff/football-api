## MODIFIED Requirements

### Requirement: Seasons without dates

A season with matches without a date SHALL count them in its tables, and SHALL refuse `as_of` with 422, since those matches can't be placed before or after a date.

#### Scenario: Season without dates

- **GIVEN** La Liga 2005-06, whose matches have no date
- **WHEN** a client GETs `/v1/seasons/{id}/standings`
- **THEN** the API responds 200 with one `LEAGUE` table of 20 rows, status `final`, counting all 380 matches

#### Scenario: Past date on a season without dates

- **WHEN** a client GETs `/v1/seasons/{la-liga-2005-06}/standings?as_of=2006-01-01`
- **THEN** the API responds 422 with an error saying the season's matches have no dates
