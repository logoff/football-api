## ADDED Requirements

### Requirement: Italian cup boxes

A cup season with `wikipedia_layout: boxes` SHALL be read from Italian Wikipedia's `{{Incontro di club}}`, one per match, with its date, its clubs, each the article the top row's cell for it links, its score, extra time, shoot-out and award. A box without `Anno` SHALL be in the season's first year from July, else the next. A date that doesn't read, or a box without both clubs, SHALL fail the season. Design D1 of `coppa-italia-from-italian-wikipedia` names the parameters.

#### Scenario: A club under its name of the time

- **GIVEN** a box whose `Squadra 1` is `Genoa` and whose home cell links `Genoa Cricket and Football Club` as `Genova 1893`
- **WHEN** it is read
- **THEN** its home club is the club of that article

### Requirement: Italian box scorers

An Italian cup box SHALL give its goals from `Marcatori 1` and `2`, one per minute of each scorer's `{{Goal}}`, `rig` marking a penalty and `aut` an own goal, listed under the side it counts for; as many for each side as the score, or none.

#### Scenario: Penalties and own goals

- **GIVEN** a 2–1 box whose `Marcatori 1` lists `Manfredini {{goal|10|rig.}}` and `Bianchi {{Goal|95}}` and whose `Marcatori 2` lists `{{Goal|30|aut}} Manfredini`
- **WHEN** it is read
- **THEN** it has three goals: Manfredini's penalty at 10, Bianchi's at 95, and an away own goal by Manfredini at 30

### Requirement: Italian cup rounds

An Italian cup box's round SHALL come from its section headings read as English rounds, dropping legs, replays and the headings that only wrap boxes (design D2 of `coppa-italia-from-italian-wikipedia`). Under headings that name no round, it SHALL come from the box's own `Turno`, without its leg; a heading the season's `rounds` names SHALL take the label given. A box whose round neither gives SHALL fail the season, naming its headings.

#### Scenario: Two legs

- **GIVEN** boxes under `Ottavi di finale / Andata` and `Ottavi di finale / Ritorno`
- **WHEN** they are read
- **THEN** both are in the `Round of 16`

#### Scenario: A bare heading

- **GIVEN** a box under `Fase finale / Tabellini` whose `Turno` is `Quarti di finale - Andata`
- **WHEN** it is read
- **THEN** it is a quarter-final

### Requirement: Italian boxes without a club's link

A club an Italian cup box shows without a link, or with a link to an article that doesn't exist, SHALL be the name it shows, and the season SHALL fail, naming it, unless `wikipedia_qids` gives that name's QID.

#### Scenario: A club without an article

- **GIVEN** a box showing `Audace Livorno` without a link, in a season whose `wikipedia_qids` gives `Audace Livorno` a QID
- **WHEN** it is read
- **THEN** its home club is the team of that QID

### Requirement: Misdated boxes

A season's `wikipedia_redated` SHALL list Italian cup boxes whose page gives the wrong date, each by the date given and the clubs it shows, with the date to read and the reason. A listed box SHALL be read on that date. An entry no box matches SHALL fail the season.

#### Scenario: A year after the final

- **GIVEN** the Coppa Italia 1964-65, whose box for SPAL v Fiorentina in the first round gives 6 September 1965, and `wikipedia_redated` listing it on 6 September 1964
- **WHEN** the season is read
- **THEN** that match is on 6 September 1964

### Requirement: Ties checked by date

A cup season read from Italian match boxes SHALL check that, after each knockout tie's last match, exactly one of its clubs plays again, and SHALL fail, naming the round, the clubs and the date, when none or both do. Groups, qualifying rounds, play-offs, the final and the third-place match SHALL NOT be checked as ties; a group's or a qualifying round's matches SHALL count as playing again, a third-place match's or a play-off's SHALL NOT. A tie with an undated match SHALL NOT be checked.

#### Scenario: A qualifier between rounds

- **GIVEN** a first round whose winners C and E then meet in a qualifier, whose winner plays the second round
- **WHEN** the season is read
- **THEN** it passes the check

#### Scenario: One club under two items

- **GIVEN** a first-round tie A v B whose winner's later matches link another article for A
- **WHEN** the season is read
- **THEN** the season fails, naming the first round, A and B, and that none of them plays again

## MODIFIED Requirements

### Requirement: Scorer coverage of a Wikipedia season

A season read from Wikipedia SHALL keep the scorers of its boxes only when every match played that isn't awarded lists them; otherwise no match SHALL keep any, and its `scorers` coverage SHALL be `none`. A cup season read from Italian match boxes SHALL instead keep each box's scorers on its own: its `scorers` coverage SHALL be `partial` when some match played that isn't awarded doesn't list as many as its score, and an awarded or unplayed match SHALL keep none. A match that keeps no scorers SHALL have no goals stored, including any an earlier sync stored. When copies of a match are merged, the scorers SHALL come from the first copy that lists them.

#### Scenario: One box without scorers

- **GIVEN** a cup season whose boxes all list their scorers except one 1–0 match
- **WHEN** the season is synced
- **THEN** none of its matches has goals and its `scorers` coverage is `none`

#### Scenario: Forfeit flagged in the seed

- **GIVEN** the 1989-90 UEFA Cup, whose box for Ajax v Austria Wien gives 0–3 but lists the 1–1 of the abandoned match, and `seeds/awarded.yaml` lists that match
- **WHEN** the season is synced
- **THEN** that match is awarded without goals, and the season's other matches keep their scorers

#### Scenario: Scorers a source stops listing

- **GIVEN** a match synced with its scorers, whose source then lists none
- **WHEN** the season is synced again
- **THEN** the match has no goals

#### Scenario: Italian cup boxes keep their scorers match by match

- **GIVEN** a Coppa Italia season from Italian Wikipedia whose boxes all list their scorers except one 1–0 match
- **WHEN** the season is synced
- **THEN** every other match has its goals, that one has none, and the season's `scorers` coverage is `partial`
