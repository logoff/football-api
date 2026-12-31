## ADDED Requirements

### Requirement: Dutch cup tables and boxes

A cup season with `wikipedia_layout: boxes` SHALL read its Dutch Wikipedia pages' results tables headed `Datum | Wedstrijd | Uitslag | Scoreverloop`, a match per row with its clubs as `Home – Away`, and their footballboxes. A bye, a withdrawal, a cancelled or an abandoned match SHALL be no match, and a row its goals cell calls `Reglementair` an awarded match.

#### Scenario: An abandoned match

- **GIVEN** a box whose score says `definitief gestaakt` and a later box with the result of the match resumed
- **WHEN** they are read
- **THEN** only the later box is a match

### Requirement: Dutch goals from the running score

A Dutch table row's goals SHALL each count for the side whose running score they raise, so an own goal counts for the side it benefits, and SHALL count only when the running score reaches the full-time score one goal at a time.

#### Scenario: A row with its goals

- **GIVEN** a row `9 oktober 1985 | Ajax – Sparta Rotterdam | 2 – 1 (0 – 0) | 54' Vanenburg 1-0, 60' Blind (e.d.) 1-1, 74' Van Basten (pen) 2-1`
- **WHEN** it is read
- **THEN** it is Ajax 2–1 Sparta on 9 October 1985, with two Ajax goals, one a penalty, and a Sparta goal that is Blind's own goal

### Requirement: Dutch cup rounds

A Dutch cup table's or box's round SHALL come from its section headings read as English rounds: numbered rounds (`Eerste ronde`, `1e ronde`) as `Round N`, qualifying and preliminary rounds by number, `Groep N` as a group, `Achtste finales`, `Kwartfinales`, `Halve finales` and `Finale` by name, wrappers and replays skipped.

#### Scenario: Rounds by number and by name

- **GIVEN** tables under `3e ronde / Replay`, `Groepsfase / Groep 13` and `Knock-outfase / 1/8 finales`
- **WHEN** they are read
- **THEN** they are in Round 3, Group 13 and the round of 16

## MODIFIED Requirements

### Requirement: French rounds with a club without a link

In a box season, a French, Portuguese or Dutch page's box showing a club without a link that the season's `wikipedia_qids` doesn't give SHALL leave out its round and every earlier round of the season's local pages; English pages MAY give those rounds as any round the local pages lack. A French, Portuguese or Dutch box the page gives no result for SHALL be left out. Italian and Spanish pages SHALL keep failing the season on a club they can't name.

#### Scenario: An amateur club in the seventh round

- **GIVEN** a French page boxing rounds 6 to 8 and the final, whose seventh round shows `Jura Dole` without a link
- **WHEN** the season is read
- **THEN** it holds round 8 and the final, and rounds 6 and 7 are left out

#### Scenario: An amateur club in the Taça's first round

- **GIVEN** the Taça de Portugal 2021-22, whose Portuguese page shows `Machico` without a link in round 1
- **WHEN** the season is read
- **THEN** it holds round 2 and every later round, and round 1 is left out

#### Scenario: Amateur clubs in the 1940s KNVB Cup

- **GIVEN** the KNVB Cup 1947-48, whose Dutch page shows the amateur clubs of rounds 1 to 4 without a link
- **WHEN** the season is read
- **THEN** it holds the quarter-finals, semi-finals and final, and the earlier rounds are left out
