## MODIFIED Requirements

### Requirement: Date and timezone semantics

The system SHALL store and emit all timestamps in UTC, ISO 8601 format with a `Z` suffix. A match whose source gives no date SHALL have a null kickoff; no date is estimated for it.

Source kickoff times are converted to UTC using, in order: an explicit offset on the match line, else the time zone configured for the source file. Sync SHALL fail for a match line with neither.

#### Scenario: Explicit offset on the line

- **GIVEN** the line `Sat Jun 14 20:00 UTC-4 @ Miami Stadium, Miami`
- **WHEN** the match is ingested
- **THEN** `kickoff_utc` is `2025-06-15T00:00:00Z`

#### Scenario: File-level time zone

- **GIVEN** `england/2024-25/1-premierleague.txt` is configured as `Europe/London` and contains `Fri Aug 16 2024 20:00`
- **WHEN** the match is ingested
- **THEN** `kickoff_utc` is `2024-08-16T19:00:00Z`

#### Scenario: Filtering by date range

- **WHEN** a client GETs `/v1/matches?from=2024-08-01&to=2024-09-01`
- **THEN** the API responds 200 with matches whose `kickoff_utc` falls within the inclusive date range

#### Scenario: Date range leaves out matches without a date

- **GIVEN** La Liga 2005-06, whose matches have no date
- **WHEN** a client GETs `/v1/matches?from=2005-08-01&to=2006-06-30`
- **THEN** none of those matches are listed

#### Scenario: Matches without a date sort last

- **GIVEN** a team with matches from La Liga 2011-12, without dates, and from La Liga 2012-13, with dates
- **WHEN** a client pages through `/v1/matches?team_id={team}` to the end
- **THEN** every dated match comes before every match without a date, and each match appears exactly once across the pages
