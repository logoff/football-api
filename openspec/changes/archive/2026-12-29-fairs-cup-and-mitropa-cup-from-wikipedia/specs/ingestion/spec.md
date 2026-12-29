## MODIFIED Requirements

### Requirement: Boxes and tables together

A table row SHALL be dropped when a match box of the same round has the same home and away clubs (a box under a leg sub-heading, such as `Finals / 1st leg`, belonging to its round), and either the row has no date or the dates agree. Extra time and shoot-outs in table scores SHALL be read as in match boxes. In such a season a box without a date is a match without a date, and takes the date of a table row that repeats it.

#### Scenario: A final in a table and a box

- **GIVEN** a season whose final appears as a table row without a date and as a match box
- **WHEN** it is read
- **THEN** it has one final, from the box

#### Scenario: A two-legged final in a table and in leg boxes

- **GIVEN** the 1928 Mitropa Cup, whose final is a two-leg table row under `Finals` and two match boxes under `Finals / 1st leg` and `Finals / 2nd leg`
- **WHEN** it is read
- **THEN** it has two final matches, the boxes, with their dates
