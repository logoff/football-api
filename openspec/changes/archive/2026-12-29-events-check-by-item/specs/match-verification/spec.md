## MODIFIED Requirements

### Requirement: Player pairing

Players SHALL be paired within one side of one match: first by Wikidata item, when the stored player's squad entry has one and the table row links an article that has the same one; then by name, ignoring case, accents, punctuation, spaces and the captain mark, with German umlauts also read as written with an `e`; then by a single shared name word; then by shirt number, when both the stored player's squad entry and the table have one; then by the closest spelling, when each is the other's closest and close enough. A player left unpaired SHALL be a difference.

#### Scenario: Accents and case

- **GIVEN** a stored `Sergej MILINKOVIC-SAVIC` and a table row `Sergej Milinković-Savić`
- **WHEN** verification runs
- **THEN** they are the same player

#### Scenario: Common name

- **GIVEN** a stored `SAAD ALSHEEB` and a table row `Saad Al-Sheeb`
- **WHEN** verification runs
- **THEN** they are the same player

#### Scenario: Umlaut written with an e

- **GIVEN** a stored `Sepp HUEGI` and a table row `Josef Hügi`
- **WHEN** verification runs
- **THEN** they are the same player

#### Scenario: Shared first names

- **GIVEN** stored `AHMED HEGAZY` and `AHMED FATHI`, and table rows `Ahmed Fathy` and `Ahmed Hegazi`
- **WHEN** verification runs
- **THEN** each is paired with the closest spelling, not by the shared word `ahmed`

#### Scenario: Nickname

- **GIVEN** a stored `Jose ALTAFINI` with squad number 18, and a table row `Mazzola` with number 18
- **WHEN** verification runs
- **THEN** they are the same player

#### Scenario: Different player

- **GIVEN** a stored starter `Frank WALLACE` and a table starter `Robert Craddock`, with no shirt numbers
- **WHEN** verification runs
- **THEN** they aren't paired, and both are differences

#### Scenario: Same item, other name

- **GIVEN** stored starters `GONZALVO II` and `GONZALVO III` at the 1950 World Cup, whose squad entries have the items of Josep Gonzalvo and Marià Gonzalvo, and table rows linking `Josep Gonzalvo` and `Marià Gonzalvo`
- **WHEN** verification runs
- **THEN** each is paired with the row of the same item, and neither is a difference
