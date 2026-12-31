## ADDED Requirements

### Requirement: French cup boxes

A cup season with `wikipedia_layout: boxes` SHALL read its French Wikipedia pages' `{{Feuille de match}}`, one per match, with its date, its clubs, each the article `équipe 1` or `équipe 2` first links, else the name it shows without the division after it, and its score from `score`, with extra time (`{{ap}}`, `a.p.`) and shoot-out (`score tab`, `t.a.b.`).

#### Scenario: A box with its clubs, date and score

- **GIVEN** a box whose `équipe 1` links `Football Club de Nantes` and then its division, whose `équipe 2` links `Le Mans Football Club`, `date` is `3 janvier 2020` and `score` `1 - 1 {{ap}}` with `score tab` `4 - 3`
- **WHEN** it is read
- **THEN** it is FC Nantes 1–1 Le Mans FC on 3 January 2020, after extra time, 4–3 on penalties

### Requirement: French forfeits and called-off matches

A French cup box whose `score` is a `Forfait` without a score, `Annulé`, struck through, or whose `titre` says it was annulled SHALL be no match. `Tapis vert` with a score SHALL be an awarded match with that score.

#### Scenario: An awarded match

- **GIVEN** a box whose `score` is `Tapis vert<br />(2 - 1)`
- **WHEN** it is read
- **THEN** it is an awarded match, 2–1

### Requirement: French box dates

A French cup box's date SHALL read as French text (`Dimanche 18 septembre 1921`, `{{1er}} octobre`) or from `{{date}}` in its forms (`{{date|3|janvier|2020}}`, `{{date|7|2|2020}}`, `{{Date|03/01/2020}}`, `{{date|3 mars}}`); one without its year SHALL be in the season's first year from July, else its last. A date that doesn't read SHALL fail the season, and a box without one SHALL be undated.

#### Scenario: A date without its year

- **GIVEN** a box in the 2019-20 season whose `date` is `Jeudi {{date|3 mars}}`
- **WHEN** it is read
- **THEN** it is on 3 March 2020

### Requirement: French box scorers

A French cup box SHALL give its goals from `buts 1` and `buts 2`, one per minute of each scorer's `{{but}}` (`{{but|12||40}}` is two), `pen` or `sp` marking a penalty and `csc` an own goal, listed under the side it counts for; as many for each side as the score, or none.

#### Scenario: Several minutes, a penalty and an own goal

- **GIVEN** a 3–1 box whose `buts 1` lists `Briand {{but|12||40}}` and `Bašić {{but|90+4|pen}}` and whose `buts 2` lists `Bamba {{but|55|csc}}`
- **WHEN** it is read
- **THEN** Briand scores at 12 and 40, Bašić a penalty at 90+4, and Bamba's goal at 55 is an own goal counted for the away side

### Requirement: French cup rounds

A French cup box's round SHALL come from its section headings read as English rounds, a heading naming both a number and a name by its name, skipping legs, replays and wrappers such as `Rencontres` or `Outre-Mer`. Under headings that name no round, it SHALL come from the box's `titre`; a heading the season's `rounds` names SHALL take the label given.

#### Scenario: Rounds by number and by name

- **GIVEN** boxes under `Septième tour / Outre-Mer`, `6e tour (seizièmes de finale)` and `Huitièmes de finale`
- **WHEN** they are read
- **THEN** they are in Round 7, the round of 32 and the round of 16

#### Scenario: A round of 64 named by the season

- **GIVEN** the Coupe de France 2019-20, whose `rounds` gives `Trente-deuxièmes de finale` as `Round 9`
- **WHEN** a box under that heading is read
- **THEN** it is in Round 9, after Round 8 and before the round of 32

### Requirement: French rounds with a club without a link

In a box season, a French page's box showing a club without a link that the season's `wikipedia_qids` doesn't give SHALL leave out its round and every earlier round of the season's local pages; English pages MAY give those rounds as any round the local pages lack. A French box the page gives no result for SHALL be left out. Italian and Spanish pages SHALL keep failing the season on a club they can't name.

#### Scenario: An amateur club in the seventh round

- **GIVEN** a French page boxing rounds 6 to 8 and the final, whose seventh round shows `Jura Dole` without a link
- **WHEN** the season is read
- **THEN** it holds round 8 and the final, and rounds 6 and 7 are left out

### Requirement: Clubs thrown out after winning

A box season MAY list, under `wikipedia_eliminated`, clubs that won a tie and were then thrown out of the cup, with the page's reason. A tie neither of whose clubs plays again SHALL pass the tie check when one of them is listed; a listed club that won no such tie SHALL fail the season.

#### Scenario: Paris FC in 2021-22

- **GIVEN** the Coupe de France 2021-22, listing Paris FC, who won their round 8 tie and were thrown out after their round of 64 match against Lyon was abandoned
- **WHEN** the season is read
- **THEN** it reads, without Paris FC playing again
