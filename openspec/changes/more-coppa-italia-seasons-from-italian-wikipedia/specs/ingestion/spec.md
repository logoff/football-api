## MODIFIED Requirements

### Requirement: Italian cup boxes

A cup season with `wikipedia_layout: boxes` SHALL be read from Italian Wikipedia's `{{Incontro di club}}`, one per match, with its date, its clubs, each the article the top row's cell for it links, its score, extra time, shoot-out and award. A box's year SHALL be `Anno`'s leading four digits, or the year closing `Giornomese` (`17 agosto 2000`); a box without either SHALL be in the season's first year from July, else the next, and one whose two years differ SHALL fail the season. A date that doesn't read, or a box without both clubs, SHALL fail the season. Design D1 of `coppa-italia-from-italian-wikipedia` names the parameters.

#### Scenario: A club under its name of the time

- **GIVEN** a box whose `Squadra 1` is `Genoa` and whose home cell links `Genoa Cricket and Football Club` as `Genova 1893`
- **WHEN** it is read
- **THEN** its home club is the club of that article

#### Scenario: The year after the day, or before a link

- **GIVEN** a box whose `Giornomese` is `17 agosto 2000`, and another whose `Anno` is `1970 [[Central European Summer Time|CEST]]`
- **WHEN** they are read
- **THEN** the first is on 17 August 2000 and the second in 1970

### Requirement: Ties checked by date

A cup season read from Italian match boxes SHALL check that, after each knockout tie's last match, exactly one of its clubs plays again, and SHALL fail, naming the round, the clubs and the date, when none or both do. Groups, qualifying rounds, play-offs, the final and the third-place match SHALL NOT be checked as ties; a group's or a qualifying round's matches SHALL count as playing again, a third-place match's or a play-off's SHALL NOT. A tie with an undated match SHALL NOT be checked. A club the season's `wikipedia_readmitted` lists, by QID with the page's reason, SHALL NOT count as playing again after a tie it lost whose other club also plays again; a listed club that no such tie needs SHALL fail the season.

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
