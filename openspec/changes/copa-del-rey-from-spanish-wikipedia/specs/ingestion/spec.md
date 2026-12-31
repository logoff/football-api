## ADDED Requirements

### Requirement: Team entries named by Wikipedia titles

A team entry MAY list title-map keys under `wikipedia`; an entry SHALL have an openfootball spelling, a QID or a key. No two entries SHALL list the same key, or the seed SHALL fail to load. Each key SHALL be in the title seed without an item, or the sync SHALL fail before it reads any season. The sync SHALL store each key as the team's external reference from `wikipedia` and SHALL match an entry to its existing team through its keys as through its QID and spellings.

#### Scenario: A key whose article has an item

- **GIVEN** an entry listing `[es] Real Madrid Club de Fútbol`, which the title seed gives Q8682
- **WHEN** the sync starts
- **THEN** it fails, naming the entry, the key and the item

#### Scenario: A club that gets a QID

- **GIVEN** a team synced from an entry listing only `[es] Club Deportivo Larramendi`, whose entry then adds a QID next to the key
- **WHEN** the next sync runs
- **THEN** the same team keeps its matches and gains the QID

### Requirement: Spanish cup boxes

A cup season with `wikipedia_layout: boxes` SHALL read its Spanish Wikipedia pages' `{{Partidos}}`, one per match, with its date, its clubs, each the article `local` or `visita` first links, else the name it shows, its score from `resultado`, with extra time (`prórroga`) and shoot-out (`resultado penalti`). Its date SHALL read as below.

#### Scenario: A box with its clubs, date and score

- **GIVEN** a box whose `local` links `Real Madrid Club de Fútbol`, whose `visita` links `Valencia Club de Fútbol`, `fecha` is `{{fecha|07|10|1969}}`, `resultado` `2:1` and `prórroga` `sí`
- **WHEN** it is read
- **THEN** it is Real Madrid 2–1 Valencia on 7 October 1969, after extra time

### Requirement: Spanish box dates

A Spanish cup box's date SHALL read from `{{fecha}}` or as Spanish text (`5 de septiembre de 1990`), with or without a weekday, time or leg around it; one without its year SHALL be in the season's first year from July, else its last. A `fecha` that doesn't read SHALL fail the season, and a box without one SHALL be undated.

#### Scenario: A date without its year

- **GIVEN** a box in the 1990-91 season whose `fecha` is `5 de septiembre`
- **WHEN** it is read
- **THEN** it is on 5 September 1990

### Requirement: Spanish box scorers

A Spanish cup box SHALL give its goals from `goleslocal` and `golesvisita`, one per minute of each scorer's `{{gol}}`, `pen.` marking a penalty and `a.g.` an own goal, listed under the side it counts for; as many for each side as the score, or none.

#### Scenario: Penalties and own goals

- **GIVEN** a 3–2 box whose `goleslocal` lists `Fornaroli {{gol|14}} {{gol|45+2|pen.}}` and whose `golesvisita` lists `Gastón {{gol|55|a.g.}}`
- **WHEN** it is read
- **THEN** Fornaroli scores at 14 and a penalty at 45+2, and Gastón's goal at 55 is an own goal counted for the away side

### Requirement: Spanish cup rounds

A Spanish cup box's round SHALL come from its section headings read as English rounds (`Dieciseisavos de final` → `Round of 32`, `2.ª ronda` → `Round 2`), skipping legs, wrappers and a tie's own heading (`Valencia - Sevilla`). Under headings that name no round, it SHALL come from the box's own `competición`; a heading the season's `rounds` names SHALL take the label given. A box whose round neither gives SHALL fail the season, naming its headings.

#### Scenario: A tie's heading under the round

- **GIVEN** a box under `Semifinales / Valencia - Sevilla / Ida`
- **WHEN** it is read
- **THEN** it is a semi-final

### Requirement: English pages in a box season

In a season with `wikipedia_layout: boxes`, an English Wikipedia pin's match boxes, and its results tables when the season reads them (`wikipedia_tables`), SHALL give only the rounds that none of the season's local pages gives, so a local box and an English box or table row of the same round never both count. An English match with the same clubs on the same day as a local box SHALL be dropped whatever its round is called.

#### Scenario: A final the Spanish article leaves out

- **GIVEN** a season whose Spanish article boxes every round but the final, and whose English final article boxes it
- **WHEN** it is read
- **THEN** the rounds come from the Spanish boxes and the final from the English box

#### Scenario: One round under two names

- **GIVEN** the Copa del Generalísimo 1962-63, whose Spanish page boxes a `Ronda previa` that the English page tables as its `First round`,
- **WHEN** it is read
- **THEN** the round's matches come from the Spanish boxes once, and none from the English table

### Requirement: English cutoff in a box season

In a season with `wikipedia_layout: boxes`, `wikipedia_from` SHALL drop only the English pages' rounds before it; the local pages' rounds SHALL all be kept. Such a season's knockout ties SHALL be checked by date (Ties checked by date), not as a complete bracket from `wikipedia_from`.

#### Scenario: An incomplete English round

- **GIVEN** a season whose Spanish page boxes its preliminary round, whose English page tables an incomplete preliminary round of other matches, and whose `wikipedia_from` is `First round`
- **WHEN** it is read
- **THEN** the preliminary round comes from the Spanish boxes alone

## MODIFIED Requirements

### Requirement: Teams resolved by Wikidata QID

A team in a Wikipedia season SHALL resolve through the Wikidata QID of the club article its box links, as `seeds/wikipedia_qids.yaml` gives it (Linked titles resolve from the seed), to the team seeded with that QID or listing it under `reference_wikidata`. A title the season seed gives a QID for (`wikipedia_qids`) SHALL take that QID instead, whether or not the map has the title. A title the map records with no item SHALL resolve to the team whose entry lists its title-map key under `wikipedia` (a Spanish title as `[es] Title`). Otherwise, a box linking an article with no QID, or a QID that no team is seeded with, SHALL fail the season, as an unknown spelling does.

#### Scenario: Known club

- **GIVEN** a box linking `Real Madrid CF`, whose QID is Q8682
- **WHEN** it is read
- **THEN** the match's team is the team seeded with Q8682, the same one the openfootball seasons use

#### Scenario: Club not seeded

- **GIVEN** a box linking a club whose QID no team in `seeds/teams.yaml` has
- **WHEN** the season is synced
- **THEN** the season fails with an error naming the article and the QID

#### Scenario: Club article that doesn't exist

- **GIVEN** the 1996–97 UEFA Cup, whose box links `Khazri Buzovna`, an article that doesn't exist, and a season seed giving `Khazri Buzovna: Q2338519`
- **WHEN** it is synced
- **THEN** the match's team is the team seeded with Q2338519

#### Scenario: Club named by its title

- **GIVEN** the Copa del Rey 1990-91, whose Spanish box links `Club Deportivo Larramendi`, which has no item, and a team entry listing `[es] Club Deportivo Larramendi` without a QID
- **WHEN** it is synced
- **THEN** the match's team is that entry's team, and every other season linking the title has the same team

#### Scenario: A red link to a club with an item

- **GIVEN** a Spanish box linking `Melilla Club de Fútbol`, which has no item, and Melilla CF's entry (Q109727833) listing `[es] Melilla Club de Fútbol`
- **WHEN** it is synced
- **THEN** the match's team is Melilla CF

### Requirement: Italian cup boxes

A cup season with `wikipedia_layout: boxes` SHALL read its Italian Wikipedia pages' `{{Incontro di club}}`, one per match, with its date, its clubs, each the article the top row's cell for it links, its score, extra time, shoot-out and award. A box's year SHALL be `Anno`'s leading four digits, or the year closing `Giornomese` (`17 agosto 2000`); a box without either SHALL be in the season's first year from July, else the next, and one whose two years differ SHALL fail the season. A date that doesn't read, or a box without both clubs, SHALL fail the season. Design D1 of `coppa-italia-from-italian-wikipedia` names the parameters.

#### Scenario: A club under its name of the time

- **GIVEN** a box whose `Squadra 1` is `Genoa` and whose home cell links `Genoa Cricket and Football Club` as `Genova 1893`
- **WHEN** it is read
- **THEN** its home club is the club of that article

#### Scenario: The year after the day, or before a link

- **GIVEN** a box whose `Giornomese` is `17 agosto 2000`, and another whose `Anno` is `1970 [[Central European Summer Time|CEST]]`
- **WHEN** they are read
- **THEN** the first is on 17 August 2000 and the second in 1970

### Requirement: Ties checked by date

A cup season read from Italian or Spanish match boxes SHALL check that, after each knockout tie's last match, exactly one of its clubs plays again, and SHALL fail, naming the round, the clubs and the date, when none or both do. Groups, qualifying rounds, play-offs, the final and the third-place match SHALL NOT be checked as ties; a group's or a qualifying round's matches SHALL count as playing again, a third-place match's or a play-off's SHALL NOT. A tie with an undated match SHALL NOT be checked, and an undated match of a later round SHALL count as playing again. A club the season's `wikipedia_readmitted` lists, by QID with the page's reason, SHALL NOT count as playing again after a tie it lost whose other club also plays again; a listed club that no such tie needs SHALL fail the season.

#### Scenario: A qualifier between rounds

- **GIVEN** a first round whose winners C and E then meet in a qualifier, whose winner plays the second round
- **WHEN** the season is read
- **THEN** it passes the check

#### Scenario: One club under two items

- **GIVEN** a first-round tie A v B whose winner's later matches link another article for A
- **WHEN** the season is read
- **THEN** the season fails, naming the first round, A and B, and that none of them plays again

#### Scenario: A club readmitted after losing

- **GIVEN** the Coppa Italia 1958-59, where Alessandria lost 0–3 to FEDIT in round 3 and was readmitted to round 4, and its seed lists Alessandria in `wikipedia_readmitted`
- **WHEN** the season is read
- **THEN** it passes the check, and without the entry it fails naming round 3, Alessandria and FEDIT

#### Scenario: A later round without dates

- **GIVEN** the Copa del Generalísimo 1972-73, whose Spanish boxes end with round 5 and whose English results table gives the round of 16 without dates
- **WHEN** it is read
- **THEN** Málaga, round 5's winner, plays again in the round of 16 and the season passes the check
