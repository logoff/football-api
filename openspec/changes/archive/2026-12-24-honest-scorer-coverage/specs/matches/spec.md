## MODIFIED Requirements

### Requirement: Goal scorers

The system SHALL record goal scorers for a match where the source data includes them. Each goal has a UUID and is linked to:

- the match, with an `ordinal` (1-based position within the match in source order)
- the scoring player: for a goal from a Wikipedia match box, the entry of the scoring side's squad (the other side's for an own goal) with the QID of the scorer's linked article, when exactly one has it; otherwise when the scorer string resolves to one member of that squad, by the steps of match-events: Event player resolution; otherwise, for a box goal whose linked article has a QID, the person of that QID (ingestion: Scorers by QID, People of goals); otherwise, for a goal of a team-season without a squad, the person its scorer name resolves to (ingestion: Scorers by name); otherwise `scorer_name` holds the raw source text, or the club's full spelling of an abbreviated name (ingestion: Scorers by name), null when the source names no scorer, and the player reference is null
- `scorer_listed_name`: the scorer as the source wrote it, null when the source names no scorer
- the side (`HOME` or `AWAY`)
- an optional `minute` and an optional `added_minute` for time added at the end of a half or of extra time (`90+5'` → 90 and 5, distinct from `95'`)
- flags: `is_own_goal`, `is_penalty`

Scorer coverage is the season's, in its own enum, from its goals whatever the source: `none` when no match lists any, `full` when every match played that isn't awarded lists as many goals as its score, after extra time and without a shoot-out (a goalless match may list none), and `partial` otherwise. A `partial` season keeps the goals it lists. The sync SHALL log, for each `partial` season, the matches whose goals don't add up, with their source line. A match without goals in a `partial` season may have had some. The README MUST state which competitions and seasons have it.

#### Scenario: Partial coverage is exposed honestly

- **GIVEN** a Premier League match where the source does not provide scorers
- **WHEN** a client requests the match with `?expand=scorers`
- **THEN** the `scorers` array is empty
- **AND** the match record includes a `coverage` field indicating `scorers: "none"`

#### Scenario: Unresolved scorer kept as text

- **GIVEN** a scorer string `Koulibaly 70'` and no single member of the scoring side's squad matching it
- **WHEN** the match is ingested
- **THEN** the goal has `scorer_player_id` null and `scorer_name` `Koulibaly`

#### Scenario: Goal in added time

- **GIVEN** a scorer string `Davy Klaassen 90+9'`
- **WHEN** the match is ingested
- **THEN** the goal has `minute` 90 and `added_minute` 9

#### Scenario: Surname that the other squad also has

- **GIVEN** Copa América 2021, Argentina v Uruguay, a home goal by `Rodríguez`, with one Rodríguez in Argentina's squad (Guido Rodríguez) and others in Uruguay's
- **WHEN** the match is ingested
- **THEN** the goal references Guido Rodríguez

#### Scenario: Own goal resolves against the other side

- **GIVEN** Euro 2021, England v Denmark, an own goal credited to England by `Kjær`
- **WHEN** the match is ingested
- **THEN** the goal references Denmark's Simon Kjær

#### Scenario: Scorer linked by the article's QID

- **GIVEN** a Wikipedia box of the Africa Cup of Nations 2021 crediting Guinea with a goal by `Keïta`, linked to the article of one of the squad's two Keïtas
- **WHEN** the match is ingested
- **THEN** the goal references the squad entry whose QID is that article's

#### Scenario: Club competition scorer linked by QID

- **GIVEN** a European Cup 1959-60 box crediting Real Madrid with goals by `Di Stéfano`, linked to Alfredo Di Stéfano's article, in a season without squads
- **WHEN** the match is ingested
- **THEN** the goals reference the person of that article's QID, and their `scorer_name` is null

#### Scenario: Season with some matches' scorers

- **GIVEN** a Bundesliga 2023-24 match whose openliga goal list doesn't add up to its score
- **WHEN** a client requests the match with `?expand=scorers`
- **THEN** the `scorers` array is empty and `coverage.scorers` is `partial`

#### Scenario: Source spelling kept

- **GIVEN** an openliga goal line `(1-0 H. Kane 12'` that the name pass links to Harry Kane
- **WHEN** the match is ingested and the identity pass runs
- **THEN** the goal references Harry Kane, `scorer_name` is null and `scorer_listed_name` is `H. Kane`

#### Scenario: Goals short of the score

- **GIVEN** a Euro 1996 openfootball file listing 3 goals over its 31 matches
- **WHEN** the season is synced
- **THEN** its `scorers` coverage is `partial`, its 3 goals are kept, and the sync logs the matches whose goals don't add up

#### Scenario: Shoot-out kicks listed as goals

- **GIVEN** a Club World Cup 2018 match drawn 3–3 after extra time whose file lists 13 goals, its shoot-out kicks among them
- **WHEN** the season is synced
- **THEN** its `scorers` coverage is `partial`

#### Scenario: Goalless matches need no list

- **GIVEN** a season whose matches all list goals adding up to their scores, except 0–0 draws, which list none
- **WHEN** the season is synced
- **THEN** its `scorers` coverage is `full`
