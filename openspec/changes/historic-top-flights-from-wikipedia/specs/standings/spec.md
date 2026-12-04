## MODIFIED Requirements

### Requirement: Matches counted

A table SHALL count each `COMPLETED` match with a score in its stage. Awarded matches count with the score the source records. Each team's points come from the competition's points per win, draw and loss for that season, plus, where that season's rules give one, a bonus point for a win by a given margin or more.

#### Scenario: Two points for a win

- **GIVEN** the World Cup's ranking rules give two points for a win until 1990
- **WHEN** a client GETs the standings of the 1986 FIFA World Cup
- **THEN** a group winner with two wins and a draw has 5 points

#### Scenario: Bonus point for a wide win

- **GIVEN** Division 1's rules from 1973-74 to 1975-76 give two points for a win and one more for a win by three goals or more
- **WHEN** a client GETs the standings of Ligue 1 1974-75
- **THEN** a team's points are twice its wins, plus its draws, plus its wins by three goals or more

## ADDED Requirements

### Requirement: Teams placed last

`seeds/standings.yaml` SHALL be able to place teams at the bottom of a season's final table whatever their points, in a given order, with a reason and a source, as a sporting judge did when relegating them. Their rows keep their results and points.

#### Scenario: Relegated while top on points

- **GIVEN** Serie A 2005-06, where Juventus finished with the most points and was placed last for Calciopoli
- **WHEN** a client GETs the standings of Serie A 2005-06
- **THEN** Juventus is 20th with its 91 points, and Inter, third on points, is 1st after the deductions of AC Milan and Fiorentina
