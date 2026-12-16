## MODIFIED Requirements

### Requirement: Cup round labels

In a season with `wikipedia_tables: true`, round labels SHALL drop the headings that only wrap rounds or split one (by region, section, zone, district, series or replay number) and a trailing `proper`, and SHALL read `Sixth round` to `Tenth round` and `Last 32` as numbered rounds and `Round of 32`. Design D5 of `domestic-cup-history-from-wikipedia` and D2 of `knvb-cup-and-taca-de-portugal` list the headings. Other seasons' labels SHALL be unchanged.

#### Scenario: Proper rounds

- **GIVEN** an FA Cup table under `Results / First round proper` and one under `Sixth round proper`
- **WHEN** they are read
- **THEN** their stages are `ROUND` with matchday 1 and `ROUND` with matchday 6

#### Scenario: Replays and regional sections

- **GIVEN** EFL Cup tables under `Third round / 2nd Replays` and `First round / Northern section`
- **WHEN** they are read
- **THEN** their stages are `ROUND` with matchday 3 and `ROUND` with matchday 1

#### Scenario: Main tournament, districts and zones

- **GIVEN** a KNVB Cup table under `Main tournament / First round`, one under `First round / Southern District`, and Taça de Portugal tables under `First round / Azores Zone` and `Second round / Série D`
- **WHEN** they are read
- **THEN** their stages are `ROUND` with matchday 1, 1, 1 and 2
