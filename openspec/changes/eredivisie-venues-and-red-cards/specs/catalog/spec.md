## MODIFIED Requirements

### Requirement: Venue catalog

The system SHALL maintain a catalog of venues referenced by matches.

A venue has:

- a UUID
- a name
- a city and country

External identifiers for a venue are stored exclusively in `external_ref`. A venue read from a Wikipedia match box is identified by its stadium's Wikidata QID, one venue for one ground whatever its name, and takes its name, city and country from `seeds/venues.yaml`; a venue that already exists with that name and city takes the QID instead of a second venue being made.

Venue records are populated only where the source provides them. Matches MAY have a `null` venue reference.

#### Scenario: Venue from a tournament match line

- **GIVEN** a match line ending `@ Lusail Iconic Stadium, Lusail`
- **WHEN** sync runs
- **THEN** a venue named `Lusail Iconic Stadium` in city `Lusail` exists and the match references it
- **AND** a repeat sync reuses the same venue UUID (natural key `(name, city)`)

#### Scenario: Fetching a venue by ID

- **WHEN** a client GETs `/v1/venues/{id}`
- **THEN** the API responds 200 with the venue's record, or 404 with the standard error envelope when unknown

#### Scenario: Venue from a Dutch match box

- **GIVEN** a 2015-16 Feyenoord home box linking `[[Stadion Feijenoord|De Kuip]]` (Q330298), and the venue seed giving Q330298 the name `Stadion Feijenoord` in `Rotterdam`
- **WHEN** sync runs
- **THEN** the match references the venue `Stadion Feijenoord` in `Rotterdam`, with the external ref `wikidata` Q330298
- **AND** a repeat sync reuses the same venue UUID
