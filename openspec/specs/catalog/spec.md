# catalog Specification

## Purpose

Expose canonical entities — competitions, seasons, teams, players, venues — that all other capabilities reference. Entities are sourced from Open Football data and Wikidata (for identifiers only), normalized into the project's own UUID space. UUIDs are the only identifiers the API accepts or exposes: in paths and in filters.

## Requirements

### Requirement: Competition catalog

The system SHALL maintain a catalog of competitions, each identified by a UUID.

A competition has:

- a display name
- a country code (ISO 3166-1 alpha-2, or ISO 3166-2 `GB-ENG` / `GB-SCT` / `GB-WLS` / `GB-NIR` for the UK home nations) for domestic competitions, or `null` for international competitions
- a `team_kind`: `CLUB` (contested by clubs) or `NATIONAL` (contested by national teams)
- a `scope`: `DOMESTIC` (within a single country), `CONTINENTAL` (within one confederation — UEFA, CONMEBOL, etc.), or `INTERCONTINENTAL` (across confederations)
- a `format`: `LEAGUE` (round-robin), `CUP` (knockout open to the national pyramid), `LEAGUE_CUP` (knockout restricted to league clubs), `SUPER_CUP` (champions' play-off) or `TOURNAMENT` (a group or league phase followed by knockouts)

External identifiers for a competition (Wikidata QID, Open Football file path, etc.) MUST NOT live on the competition row; they are stored exclusively in `external_ref`.

In-scope competitions are:

| Name                           | team_kind | scope            | format     |
| ------------------------------ | --------- | ---------------- | ---------- |
| Premier League                 | CLUB      | DOMESTIC         | LEAGUE     |
| Football League First Division | CLUB      | DOMESTIC         | LEAGUE     |
| La Liga                        | CLUB      | DOMESTIC         | LEAGUE     |
| Segunda División               | CLUB      | DOMESTIC         | LEAGUE     |
| Bundesliga                     | CLUB      | DOMESTIC         | LEAGUE     |
| Serie A                        | CLUB      | DOMESTIC         | LEAGUE     |
| Ligue 1                        | CLUB      | DOMESTIC         | LEAGUE     |
| Eredivisie                     | CLUB      | DOMESTIC         | LEAGUE     |
| Primeira Liga                  | CLUB      | DOMESTIC         | LEAGUE     |
| Campeonato Brasileiro Série A  | CLUB      | DOMESTIC         | LEAGUE     |
| Argentine Primera División     | CLUB      | DOMESTIC         | LEAGUE     |
| FA Cup                         | CLUB      | DOMESTIC         | CUP        |
| EFL Cup                        | CLUB      | DOMESTIC         | LEAGUE_CUP |
| Copa del Rey                   | CLUB      | DOMESTIC         | CUP        |
| DFB-Pokal                      | CLUB      | DOMESTIC         | CUP        |
| Coppa Italia                   | CLUB      | DOMESTIC         | CUP        |
| Coupe de France                | CLUB      | DOMESTIC         | CUP        |
| KNVB Cup                       | CLUB      | DOMESTIC         | CUP        |
| Taça de Portugal               | CLUB      | DOMESTIC         | CUP        |
| UEFA Super Cup                 | CLUB      | CONTINENTAL      | SUPER_CUP  |
| FA Community Shield            | CLUB      | DOMESTIC         | SUPER_CUP  |
| Supercopa de España            | CLUB      | DOMESTIC         | SUPER_CUP  |
| DFL-Supercup                   | CLUB      | DOMESTIC         | SUPER_CUP  |
| Supercoppa Italiana            | CLUB      | DOMESTIC         | SUPER_CUP  |
| Trophée des Champions          | CLUB      | DOMESTIC         | SUPER_CUP  |
| Intercontinental Cup           | CLUB      | INTERCONTINENTAL | SUPER_CUP  |
| UEFA Champions League          | CLUB      | CONTINENTAL      | TOURNAMENT |
| UEFA Europa League             | CLUB      | CONTINENTAL      | TOURNAMENT |
| UEFA Conference League         | CLUB      | CONTINENTAL      | TOURNAMENT |
| UEFA Cup Winners' Cup          | CLUB      | CONTINENTAL      | TOURNAMENT |
| Inter-Cities Fairs Cup         | CLUB      | CONTINENTAL      | TOURNAMENT |
| Mitropa Cup                    | CLUB      | CONTINENTAL      | TOURNAMENT |
| CONMEBOL Copa Libertadores     | CLUB      | CONTINENTAL      | TOURNAMENT |
| CONMEBOL Copa Sudamericana     | CLUB      | CONTINENTAL      | TOURNAMENT |
| FIFA Club World Cup            | CLUB      | INTERCONTINENTAL | TOURNAMENT |
| FIFA World Cup                 | NATIONAL  | INTERCONTINENTAL | TOURNAMENT |
| UEFA European Championship     | NATIONAL  | CONTINENTAL      | TOURNAMENT |
| CONMEBOL Copa América          | NATIONAL  | CONTINENTAL      | TOURNAMENT |
| CAF Africa Cup of Nations      | NATIONAL  | CONTINENTAL      | TOURNAMENT |

#### Scenario: Listing competitions

- **WHEN** a client GETs `/v1/competitions`
- **THEN** the API responds 200 with all in-scope competitions, paginated

#### Scenario: Fetching a competition by ID

- **WHEN** a client GETs `/v1/competitions/{id}` for a known UUID
- **THEN** the API responds 200 with the competition's full record
- **AND** when the UUID is unknown the API responds 404 with the standard error envelope

#### Scenario: Non-UUID identifier is rejected

- **WHEN** a client GETs `/v1/competitions/premier-league` or `/v1/seasons?competition_id=premier-league`
- **THEN** the API responds 422 with the standard error envelope, because every identifier must be a UUID

#### Scenario: Filtering competitions by format

- **WHEN** a client GETs `/v1/competitions?format=CUP`
- **THEN** the response lists the FA Cup, Copa del Rey, DFB-Pokal, Coppa Italia, Coupe de France, KNVB Cup and Taça de Portugal, and no other competition

#### Scenario: Unknown format filter

- **WHEN** a client GETs `/v1/competitions?format=FRIENDLY`
- **THEN** the API responds 422 with the standard error envelope

#### Scenario: The Fairs Cup apart from the UEFA Cup

- **GIVEN** the Inter-Cities Fairs Cup and the UEFA Europa League in the catalog
- **WHEN** a client lists their seasons
- **THEN** the Fairs Cup's run from 1955-58 to 1970-71 and the Europa League's start at 1971-72, the first UEFA Cup

### Requirement: Season catalog

The system SHALL track one or more seasons per competition. Each season has:

- a reference to its competition
- a label (e.g. `2024-25`, `2022`)
- a start and end date, null for a season whose matches have no dates
- a status: `SCHEDULED`, `IN_PROGRESS`, `COMPLETED`

The seasons ingested for each competition are those listed in its seed. The five domestic leagues list every season their source provides: Premier League 1992-93, Bundesliga 1963-64 (up to 2009-10 from Italian Wikipedia, with match dates), La Liga 1929 (1929 and 1929-30 from Spanish Wikipedia's match lists, with match dates; 1930-31 to 1999-00 but 1986-87 dated from Russian Wikipedia's results grids; then up to 2011-12 from English Wikipedia), Serie A 1929-30 (up to 2012-13 from Italian Wikipedia, with match dates, without 1945-46) and Ligue 1 1932-33 (Division 1 until 2001-02; up to 2013-14 from English Wikipedia, without the war years 1939-45), each up to 2026-27. The Football League First Division, the English top flight before the Premier League, lists 1888-89 to 1991-92 without the war years 1915-19 and 1939-46: up to 1892-93 from openfootball, then from English Wikipedia without match dates. The Eredivisie lists 1956-57 to 2026-27, up to 2017-18 from Wikipedia: from Dutch Wikipedia's match boxes, with match dates, in the seasons whose boxes have no more wrong scores than the source they would replace and whose dates agree with Italian Wikipedia's where it gives them, from 2010-11 with kickoff times, attendances, referees and scorers; otherwise from Italian Wikipedia with match dates where its tables agree with English Wikipedia's grid in every score, otherwise from English Wikipedia's grid, with the match dates of the Dutch boxes in 1959-60 and 1961-62 and of the Italian tables in 1957-58, 2005-06 and 2006-07, and without in the others; then from openfootball. The Primeira Liga lists 1934-35 to 2026-27, up to 2017-18 from Wikipedia: 2017-18 from Italian Wikipedia's paired matchday tables, with match dates; the others without match dates, from Portuguese Wikipedia's results grids, except the seasons whose Portuguese grid is missing or has a score wrong that English Wikipedia's has right, which come from English Wikipedia's; then from openfootball. Campeonato Brasileiro Série A lists 2003, 2006, 2007 and 2009 to 2026, and the Argentine Primera División 1961, the Metropolitano championships of 1973, 1975, 1977, 1978 and 1981 to 1984, 2014, 2015, 2016-17 to 2019-20 and 2021 to 2024. Série A takes 2005 and 2008 from Portuguese Wikipedia's results grids, without match dates, and its other seasons up to 2017 from English Wikipedia's. The Primera División takes its seasons up to 2017-18 from Spanish Wikipedia's match lists, with dates and kickoff times where they give them, except 2015, from English Wikipedia's grid, and later seasons from openfootball. Segunda División lists every season its source provides in full, 2012-13 to 2024-25. The domestic cups list every completed season their source provides in full: FA Cup, EFL Cup and DFB-Pokal 2018-19 to 2024-25, Copa del Rey and Coppa Italia 2020-21 to 2024-25, and Coupe de France, KNVB Cup and Taça de Portugal 2024-25. Before those, they list every season English Wikipedia gives a complete bracket for, from its earliest complete round, read from its match boxes and results tables: FA Cup from 1871-72, EFL Cup from 1960-61, Copa del Rey from 1903, DFB-Pokal from 1952-53, Coppa Italia from 1922, Coupe de France from 1917-18, KNVB Cup from 1898-99 and Taça de Portugal from 1938-39. Some of those seasons hold only their final, when that's all the article gives. The Copa del Rey takes the 35 seasons whose Spanish Wikipedia article boxes its matches, and whose ties check, from that article instead, with their dates and the scorers the boxes give, and from English Wikipedia only the rounds the Spanish article leaves out. The Coupe de France takes the 21 seasons whose French Wikipedia article boxes its matches from that article instead, with their dates and the scorers the boxes give, from the first round in which every club can be named: 1917-18 to 1921-22, 1928-29, 1929-30, 2000-01 and 2011-12 to 2023-24, six of which English Wikipedia has no article for. The Taça de Portugal takes 2019-20 to 2023-24 from Portuguese Wikipedia's match boxes, with their dates and scorers, from the first round in which every club can be named. The KNVB Cup takes 47 seasons from 1904-05 to 2023-24 from Dutch Wikipedia's results tables and match boxes, with their dates and scorers, 16 of which English Wikipedia has no article for. The Coppa Italia takes the 50 seasons whose Italian Wikipedia article boxes every match from that article instead, with their dates and scorers: 1935-36 to 1942-43, 1958-59 to 1966-67, 1968-69 to 1989-90, 1995-96, 1997-98 to 2001-02 and 2003-04 to 2007-08. A round is kept only when every club in it has a Wikidata item or a team entry naming its article, and the KNVB Cup and Taça de Portugal list only the seasons that have an English Wikipedia article. The international competitions list every edition their source provides with a date for every match: UEFA Champions League 1955-56 to 2025-26 (the European Cup up to 1991-92; up to 2010-11 from English Wikipedia, see `season-sources`), UEFA Europa League 1971-72 to 2024-25 (the UEFA Cup up to 2008-09; up to 2019-20 from English Wikipedia), UEFA Cup Winners' Cup 1960-61 to 1998-99 (from English Wikipedia), UEFA Conference League 2021-22 to 2024-25, CONMEBOL Copa Libertadores 1960 to 2026 (up to 2011 from English Wikipedia, only 1960–1966, 1968, 1995, 1996 and 2007–2011, the editions whose every match has a dated match box), FIFA Club World Cup 2000 to 2025, FIFA World Cup 1930 to 2026, UEFA European Championship 1960 to 2024 (1984 and 1992 from English Wikipedia), CONMEBOL Copa América 1916 to 2024 (every edition up to 2019 from English Wikipedia, except 2011), CONMEBOL Copa Sudamericana 2012 to 2025 (2025 from English Wikipedia), and CAF Africa Cup of Nations 1957 to 2025 (from English Wikipedia). Editions in progress are included. The super cups list every official edition English Wikipedia has a match box for, each from English Wikipedia: UEFA Super Cup 1973 to 2025 (the European Super Cup up to 1994), FA Community Shield 1908 to 2025 (the FA Charity Shield up to 2001; without 1950 and 1961, which an FA XI played, and the editions without a match box), Supercopa de España 1982 to 2026, DFL-Supercup 1987 to 1996 and 2010 to 2025, Supercoppa Italiana 1988 to 2025-26, and Trophée des Champions 1995 to 2025.

#### Scenario: Listing seasons for a competition

- **WHEN** a client GETs `/v1/seasons?competition_id={uuid}`
- **THEN** the API responds 200 with all seasons of that competition

#### Scenario: Dated Bundesliga history

- **GIVEN** the Bundesliga seeded with 1963-64 to 2009-10 from Italian Wikipedia
- **WHEN** a client GETs a 1977-78 Bundesliga match after a sync
- **THEN** it has its date and matchday, and no kickoff time

#### Scenario: Several seasons of one competition

- **GIVEN** the Bundesliga is seeded with the 64 seasons from 1963-64 to 2026-27
- **WHEN** a client GETs `/v1/seasons?competition_id={bundesliga}` after a sync
- **THEN** the response lists those 64 seasons: 1963-64 and 1964-65 with 240 matches, 1991-92 with 380, and every other season with 306
- **AND** 2026-27 has status `IN_PROGRESS` while it has both played and unplayed matches

#### Scenario: Full history of another league

- **GIVEN** the Premier League is seeded with the 35 seasons from 1992-93 to 2026-27
- **WHEN** a client GETs `/v1/seasons?competition_id={premier-league}` after a sync
- **THEN** the response lists those 35 seasons
- **AND** the 22-club seasons 1992-93 to 1994-95 have 462 matches each and every later season has 380

#### Scenario: Second tier

- **GIVEN** Segunda División is seeded with the 13 seasons from 2012-13 to 2024-25
- **WHEN** a client GETs `/v1/seasons?competition_id={segunda-division}` after a sync
- **THEN** the response lists those 13 seasons, each with 22 clubs and 462 matches
- **AND** 2025-26 is not listed, because its source stops after 131 results

#### Scenario: League size changes between seasons

- **GIVEN** Ligue 1 has 20 clubs up to 2022-23 and 18 from 2023-24
- **WHEN** Ligue 1 is synced
- **THEN** 2022-23 has 380 matches and 2023-24 has 306

#### Scenario: League beyond the big five

- **GIVEN** the Primeira Liga is seeded with the 93 seasons from 1934-35 to 2026-27
- **WHEN** a client GETs `/v1/seasons?competition_id={primeira-liga}` after a sync
- **THEN** the response lists those 93 seasons
- **AND** 1934-35 to 2017-18 have no start or end date, and 2018-19 onwards have dates

#### Scenario: Eredivisie season from Dutch Wikipedia

- **GIVEN** the Eredivisie 2015-16 seeded from Dutch Wikipedia's match page
- **WHEN** a client GETs Feyenoord v FC Utrecht, its first matchday, after a sync
- **THEN** it is 3–2 on 8 August 2015, kicking off at 20:45 Amsterdam time, before 47,500, with Kevin Blom as referee and its five goals' scorers
- **AND** the season's `source` names Dutch Wikipedia and `CC-BY-SA-4.0`

#### Scenario: Eredivisie season dated by another page

- **GIVEN** the Eredivisie 1959-60, read from English Wikipedia's grid and dated by Dutch Wikipedia's match page
- **WHEN** it is synced
- **THEN** each of its 306 matches has the grid's score and the date and matchday of the Dutch box for its fixture

#### Scenario: Eredivisie season kept on English Wikipedia

- **GIVEN** the Eredivisie 1970-71, whose Dutch match page has 14 scores wrong by both Wikipedias' tables and whose English grid has none
- **WHEN** it is synced
- **THEN** it comes from English Wikipedia's grid, without dates

#### Scenario: Primeira Liga season from Portuguese Wikipedia

- **GIVEN** the Primeira Liga 1994-95 seeded from Portuguese Wikipedia's grid
- **WHEN** a client GETs its matches after a sync
- **THEN** FC Porto v Tirsense is 4–0 and FC Porto v União de Leiria is 2–0, as the final tables of both Wikipedias count them
- **AND** the season's `source` names Portuguese Wikipedia and `CC-BY-SA-4.0`

#### Scenario: Primeira Liga season from Italian Wikipedia

- **GIVEN** the Primeira Liga 2017-18 seeded from Italian Wikipedia's paired matchday tables
- **WHEN** a client GETs Porto v Benfica after a sync
- **THEN** it is 0–0 on matchday 13, on 1 December 2017, without a kickoff time

#### Scenario: Primeira Liga season kept on English Wikipedia

- **GIVEN** the Primeira Liga 2009-10, whose Portuguese grid gives Belenenses v Sporting as 4–0
- **WHEN** it is synced
- **THEN** it comes from English Wikipedia's grid, with Belenenses 0–4 Sporting

#### Scenario: South American league from two sources

- **GIVEN** Campeonato Brasileiro Série A is seeded with 2003 and 2005 to 2026
- **WHEN** a client GETs `/v1/seasons?competition_id={serie-a-brazil}` after a sync
- **THEN** the response lists those 23 seasons
- **AND** 2003 has 24 clubs and 552 matches without dates, and 2018 onwards have dates

#### Scenario: Metropolitano as a season

- **GIVEN** the Primera División seeded with `1975 Metropolitano` from Spanish Wikipedia
- **WHEN** a client GETs its seasons after a sync
- **THEN** `1975 Metropolitano` is listed with 20 clubs and 380 dated matches

#### Scenario: Season stopped early

- **GIVEN** Ligue 1 2019-20, stopped after 279 matches, with its remaining fixtures marked cancelled in the source
- **WHEN** it is synced
- **THEN** the season has 380 matches: 279 `COMPLETED` and 101 `CANCELLED` without a score
- **AND** the season's status is `COMPLETED`

#### Scenario: Cup season

- **GIVEN** the DFB-Pokal 2024-25, with two rounds numbered by the source and then named rounds down to the final
- **WHEN** it is synced
- **THEN** the season has 63 `COMPLETED` matches and status `COMPLETED`

#### Scenario: Cup history with gaps

- **GIVEN** the KNVB Cup is seeded with the 59 seasons English Wikipedia has an article for, from 1898-99 to 2023-24, and 2024-25 from openfootball
- **WHEN** a client GETs `/v1/seasons?competition_id={knvb-cup}` after a sync
- **THEN** the response lists those 60 seasons, with none from 1903-04 to 1968-69
- **AND** most seasons from 1970-71 to 2006-07 hold only their final, and 2024-25 holds 109 matches with dates

#### Scenario: Full history of a tournament

- **GIVEN** the FIFA World Cup is seeded with every edition from 1930 to 2026
- **WHEN** a client GETs `/v1/seasons?competition_id={world-cup}` after a sync
- **THEN** the response lists 23 seasons, the 1930 one with 18 matches and the 2026 one with 104

#### Scenario: Edition without dates for every match

- **GIVEN** a tournament edition whose source dates some of its matches and lists others without a date
- **WHEN** the seeds are reviewed
- **THEN** that edition is read from English Wikipedia if its match boxes have every date, and otherwise isn't listed and the README names it as a known gap

#### Scenario: Euro editions without dates in openfootball

- **GIVEN** Euro 1984 and Euro 1992, whose openfootball files list the group matches without a date, are seeded from Wikipedia
- **WHEN** a client GETs `/v1/seasons?competition_id={euro}` after a sync
- **THEN** the response lists 17 seasons from 1960 to 2024
- **AND** 1984 and 1992 have 15 matches each, every one with a date

#### Scenario: European Cup history

- **GIVEN** the Champions League is seeded with 1955-56 to 2010-11 from Wikipedia and 2011-12 onwards from openfootball
- **WHEN** a client GETs `/v1/seasons?competition_id={champions-league}` after a sync
- **THEN** the response lists every season from 1955-56, the 1955-56 one with 29 matches
- **AND** seasons up to 1993-94 hold every round, since all of them were the competition proper, while from 1994-95 the qualifying rounds are left out

#### Scenario: La Liga history

- **GIVEN** La Liga is seeded with 1929 to 2011-12 from Wikipedia and 2012-13 onwards from openfootball
- **WHEN** a client GETs `/v1/seasons?competition_id={la-liga}` after a sync
- **THEN** the response lists 96 seasons, from `1929` with 90 matches, with no seasons from 1936-37 to 1938-39
- **AND** 1929 and 1929-30 have every match dated, from 10 February 1929 to 30 March 1930
- **AND** the seasons from 1930-31 to 1999-00 but 1986-87 have their matches dated from Russian Wikipedia, except 28 whose score it gives otherwise, which have a null kickoff
- **AND** 1986-87 and the seasons from 2000-01 to 2011-12 have no start or end date, and every one of their matches has a null kickoff

#### Scenario: Cup Winners' Cup

- **GIVEN** the Cup Winners' Cup is seeded with 1960-61 to 1998-99 from Wikipedia
- **WHEN** a client GETs `/v1/seasons?competition_id={cup-winners-cup}` after a sync
- **THEN** the response lists 39 seasons, each a knockout from its first round to the final
- **AND** from 1994-95 the qualifying round is left out

#### Scenario: UEFA Cup history

- **GIVEN** the Europa League is seeded with 1971-72 to 2019-20 from Wikipedia and 2020-21 onwards from openfootball
- **WHEN** a client GETs `/v1/seasons?competition_id={europa-league}` after a sync
- **THEN** the response lists every season from 1971-72
- **AND** 2004-05 to 2008-09 have eight groups of five teams, each played once

#### Scenario: Copa América history

- **GIVEN** the Copa América is seeded with every edition from 1916 to 2019 from Wikipedia, except 2011, and 2011, 2021 and 2024 from openfootball
- **WHEN** a client GETs `/v1/seasons?competition_id={copa-america}` after a sync
- **THEN** the response lists 48 seasons, from `1916` with 7 matches
- **AND** the two editions played in 1959 are labelled `1959 Argentina` and `1959 Ecuador`
- **AND** 1967 has no qualifying round

#### Scenario: Africa Cup of Nations history

- **GIVEN** the Africa Cup of Nations seeded with its 35 editions from 1957 to 2025, pinned to Wikipedia revisions
- **WHEN** a client GETs `/v1/seasons?competition_id={afcon}` after a sync
- **THEN** the response lists those 35 seasons, the 2021 edition labelled `2021` with its matches in January and February 2022
- **AND** each season's `source` names English Wikipedia and `CC-BY-SA-4.0`

#### Scenario: Copa Sudamericana from two sources

- **GIVEN** the Copa Sudamericana seeded with 2012 to 2024 from openfootball and 2025 pinned to a Wikipedia revision
- **WHEN** a client GETs `/v1/seasons?competition_id={sudamericana}` after a sync
- **THEN** the response lists 14 seasons, 2012 to 2025
- **AND** the 2016 final's two legs are `CANCELLED` without a score

#### Scenario: English First Division history

- **GIVEN** the Football League First Division is seeded with 1888-89 to 1991-92
- **WHEN** a client GETs `/v1/seasons?competition_id={first-division}` after a sync
- **THEN** the response lists 93 seasons, from 1888-89 with 132 matches to 1991-92 with 462, with none from 1915-16 to 1918-19 or from 1939-40 to 1945-46
- **AND** 1888-89 to 1892-93 have dates, and the later seasons have none

#### Scenario: Division 1 with a final

- **GIVEN** Ligue 1 1932-33, played in two groups of ten and a final
- **WHEN** it is synced
- **THEN** it has 181 matches: 90 in each group and the final, which Olympique Lillois won 4–3 against AS Cannes

#### Scenario: Super cup editions

- **GIVEN** the UEFA Super Cup is seeded with its editions from English Wikipedia
- **WHEN** a client GETs `/v1/seasons?competition_id={uuid}` for it
- **THEN** the seasons run from `1973` to `2025`, without `1974`, `1981` and `1985`, when it wasn't played
- **AND** the `1973` season's two matches are dated January 1974, at stage `FINAL`

#### Scenario: Historic cup season

- **GIVEN** the FA Cup is seeded with 1958-59 from English Wikipedia, kept from the first round
- **WHEN** a client GETs its matches
- **THEN** they run from the first round to the final, with their dates, including replays

#### Scenario: Intercontinental Cup editions

- **GIVEN** the Intercontinental Cup is seeded with its editions from English Wikipedia
- **WHEN** a client GETs `/v1/seasons?competition_id={uuid}` for it
- **THEN** the seasons run from `1960` to `2004`, without `1975` and `1978`, when it wasn't played
- **AND** the `1961` season has three matches at stage `FINAL`: two legs and the play-off Peñarol won 2–1
- **AND** the `1974` season's two matches are dated March and April 1975

#### Scenario: Copa Libertadores history

- **GIVEN** the Copa Libertadores seeded with 15 editions from 1960 to 2011 pinned to Wikipedia revisions, and 2012 onwards from openfootball
- **WHEN** a client GETs `/v1/seasons?competition_id={libertadores}` after a sync
- **THEN** the response lists 30 seasons: 1960 to 1966, 1968, 1995, 1996 and 2007 to 2026
- **AND** the `1960` season has 13 matches, every one with a date, and the 1967 and 1969 to 2006 editions other than 1995 and 1996 are not listed
- **AND** the `1963` season's Botafogo v Millonarios group match, which wasn't played, is `CANCELLED` without a score

#### Scenario: Coppa Italia season from Italian Wikipedia

- **GIVEN** the Coppa Italia 1985-86 seeded from Italian Wikipedia
- **WHEN** a client GETs its matches after a sync
- **THEN** it has 150 matches from the first round's groups to the final, each with its date, and its `scorers` coverage is `full`

#### Scenario: More Coppa Italia seasons from Italian Wikipedia

- **GIVEN** the Coppa Italia 1972-73, whose English article gives only its final and whose Italian article boxes all 95 matches
- **WHEN** its seasons are listed and its matches read
- **THEN** 1972-73 holds the 95 matches, each with its date

#### Scenario: Copa del Rey season from Spanish Wikipedia

- **GIVEN** the Copa del Rey 1990-91, whose Spanish article boxes every round, Club Deportivo Larramendi's first-round tie among them
- **WHEN** a client lists its matches
- **THEN** every round is listed, dated, with Larramendi as a team of its own

#### Scenario: Coupe de France season from French Wikipedia

- **GIVEN** the Coupe de France 2019-20, whose French article boxes every match from round 7, and whose English article starts at the round of 32
- **WHEN** a client lists its matches
- **THEN** rounds 7 to 9 and every later round are listed, each match dated

#### Scenario: Taça de Portugal season from Portuguese Wikipedia

- **GIVEN** the Taça de Portugal 2019-20, whose Portuguese article boxes every match from round 1, and whose English article starts at the fifth round
- **WHEN** a client lists its matches
- **THEN** rounds 1 to 4 and every later round are listed, each match dated

#### Scenario: KNVB Cup season from Dutch Wikipedia

- **GIVEN** the KNVB Cup 1985-86, whose English article gives only the final and whose Dutch article gives every round as results tables
- **WHEN** a client lists its matches
- **THEN** every round from the first is listed, each match dated, with its scorers

### Requirement: Team catalog

The system SHALL maintain a catalog of teams of two kinds: `CLUB` (e.g. Real Madrid) and `NATIONAL` (e.g. Spain).

A team has:

- a display name
- a primary country
- the kind (`CLUB` | `NATIONAL`)
- a many-to-many relationship with seasons (the seasons in which this team participated)

External identifiers for a team are stored exclusively in `external_ref`.

Team identity is defined by the curated seed file `seeds/teams.yaml`, which lists each team's name, kind, country, Wikidata QID, and every Open Football spelling of its name. A team that appears only in seasons sourced from Wikipedia needs no spelling: its QID identifies it. A club without a Wikidata item that only Wikipedia's match boxes give is identified by the titles of the articles they link for it, which its entry lists; it has no QID. An entry is matched to its existing row through those external identifiers, so editing a name never creates a second team. Sync SHALL NOT create a team that is not in this file.

#### Scenario: Fetching a team by ID

- **WHEN** a client GETs `/v1/teams/{id}`
- **THEN** the API responds 200 with the team's record
- **AND** when `?expand=seasons` is provided, the response includes the team's participating seasons

#### Scenario: Teams of a competition season

- **WHEN** a client GETs `/v1/teams?season_id={uuid}`
- **THEN** the API responds 200 with the teams that took part in that season

#### Scenario: Unknown team name in a source file

- **GIVEN** a source match line naming `Manchester Utd FC`, which is not listed under any team in `seeds/teams.yaml`
- **WHEN** sync runs
- **THEN** sync fails with an error naming the file, line number, and unresolved name
- **AND** no team row is created

#### Scenario: Team known only from Wikipedia seasons

- **GIVEN** a team seeded with name, kind, country and QID, and no Open Football spelling
- **WHEN** the seeds load and a Wikipedia season linking its article syncs
- **THEN** the load succeeds and the team takes part in that season

#### Scenario: A club without a Wikidata item

- **GIVEN** an entry listing `[es] Club Deportivo Larramendi`, whose article has no item
- **WHEN** a client GETs the team
- **THEN** the response has its name and country, and no Wikidata QID

### Requirement: Player catalog

The system SHALL maintain a catalog of players, created **only** from Open Football squad files, for seasons without them from their pinned Wikipedia squads articles, and from the Wikidata QIDs of Wikipedia box scorers (ingestion: Scorers by QID). A player is a person: one record for every squad entry the identity rule (ingestion: Player identity) finds to be the same person, across teams, seasons and competitions, together with the goals whose scorer has that person's QID; a player no squad lists is a person of their goals alone.

A player has:

- a UUID
- a `display_name`: the Wikipedia spelling of the person's most recent squad entry that has one (ingestion: Wikipedia squad articles); without one, the spelling with diacritics when the person's squad entries differ only in accents, case or punctuation, and otherwise the spelling of their most recent squad entry, as the source writes it
- optional `full_name`, `given_name`, `family_name` — filled only where the source marks the surname (capitals) or from Wikidata; never by guessing a split, and null when the shown spelling doesn't match the squad entry that marks them
- an optional birth year and date of birth, from Wikipedia when any of the person's squad entries has a Wikipedia date, and otherwise from the squad files
- an optional nationality and primary position, taken from the person's most recent squad entry
- an optional `wikidata_id`, the QID of the article their Wikipedia rows link

A squad entry is one person in one team-season. It has the team, the season, the name as that squad file writes it (followed by the shirt number in parentheses when the squad lists that name for two players), an optional shirt number, an optional position, an optional nationality, and, when a Wikipedia row matched it, the name as Wikipedia writes it.

External identifiers for a player are stored exclusively in `external_ref`.

Player coverage is:

- **complete** for every FIFA World Cup (1930–2026) and FIFA Club World Cup (2000–2025), and for Euro 2021 and 2024 and Copa América 2021 and 2024: Open Football publishes full squad lists for them.
- **complete** for every other Euro (1960–2016) and Copa América (1916–2019), and every Africa Cup of Nations (1957–2025): their squads come from English Wikipedia's squads articles.
- **none** for the other seasons, including every domestic league and cup: neither source has squads for them.

#### Scenario: Listing players for a team-season

- **WHEN** a client GETs `/v1/players?team_id={spain}&season_id={euro-2024}`
- **THEN** the API responds 200 with players who appeared in that team-season, each once

#### Scenario: One person across competitions

- **GIVEN** Lionel Messi's squad entries at the 2022 World Cup, the 2024 Copa América and the 2025 Club World Cup
- **WHEN** a client GETs `/v1/players/{id}?expand=squads` with the UUID of any of them
- **THEN** the response is one player whose `squads` lists all three team-seasons

#### Scenario: Spellings that differ only in accents

- **GIVEN** squad entries `Luka Modric` (World Cup 2022) and `Luka Modrić` (Euro 2024), both born in 1985 and both for Croatia
- **WHEN** the squads are ingested
- **THEN** they are one player whose `display_name` is `Luka Modrić`
- **AND** each squad entry keeps the name its file writes

#### Scenario: Wikipedia spelling shown

- **GIVEN** a player whose only squad entry, `Kim Teaho` for Jeonbuk Hyundai Motors at the 2016 Club World Cup, matched the Wikipedia row `Kim Tae-ho`
- **WHEN** a client GETs `/v1/players/{id}?expand=squads`
- **THEN** `display_name` is `Kim Tae-ho`
- **AND** the squad entry has `listed_name` `Kim Teaho` and `wikipedia_name` `Kim Tae-ho`

#### Scenario: Wikipedia date of birth wins

- **GIVEN** the 1930 World Cup squad entry `Guillermo Stabile` for Argentina, born 1906-01-17 by the squad file and 1905-01-17 by the pinned Wikipedia row
- **WHEN** a client GETs `/v1/players/{id}`
- **THEN** `dob` is `1905-01-17` and `birth_year` is 1905

#### Scenario: Nationality per squad

- **GIVEN** Ferenc Puskás's squad entries for Hungary (1954) and Spain (1962), with the same date of birth
- **WHEN** a client GETs `/v1/players/{id}?expand=squads`
- **THEN** the player's `nationality` is `ES`, from the most recent squad entry
- **AND** the 1954 squad entry has nationality `HU` and the 1962 one `ES`

#### Scenario: Names are not split by guessing

- **GIVEN** a squad line `Frenkie de Jong, MF`
- **WHEN** the player is ingested
- **THEN** `display_name` is `Frenkie de Jong`
- **AND** `given_name` and `family_name` are null

#### Scenario: Capitalised surname marks the split

- **GIVEN** a Club World Cup squad line `Lionel MESSI`, matched to the Wikipedia row `Lionel Messi`
- **WHEN** the player is ingested
- **THEN** `display_name` is `Lionel Messi`, `given_name` is `Lionel`, `family_name` is `Messi`
- **AND** no stored name field contains the source capitalisation

#### Scenario: Fully capitalised name is a known-as name

- **GIVEN** a Club World Cup squad line `MARQUINHOS (BRA)`
- **WHEN** the player is ingested
- **THEN** `display_name` is `Marquinhos`
- **AND** `given_name` and `family_name` are null

#### Scenario: Documented missing coverage

- **WHEN** a client GETs `/v1/players?team_id={manchester-united}&season_id={premier-league-2024-25}`
- **THEN** the API responds 200 with an empty list
- **AND** the response includes a `coverage` field indicating `players: "none"`

#### Scenario: Squad list without shirt numbers

- **GIVEN** the 1930 World Cup squad line `Jimmy DOUGLAS, GK, b. 1898/01/12`, with no shirt number
- **WHEN** the squads are ingested
- **THEN** a player `Jimmy Douglas` exists with a squad entry for the United States in 1930, with goalkeeper as position and no shirt number

#### Scenario: Player QID

- **WHEN** a client GETs `/v1/players/{id}` for Thomas Müller
- **THEN** `wikidata_id` is `Q43666`

#### Scenario: Squad line without a birth date

- **GIVEN** the 1930 World Cup squad line `Alberto DENEGRI, MF,`, with no birth date
- **WHEN** the squads are ingested
- **THEN** Peru's 1930 squad has the entry `Alberto Denegri`, with midfielder as position and no birth year

#### Scenario: Manager line before 1954

- **GIVEN** the 1934 World Cup squad line `James McREA (SCO), MG, b. 1894/09/02` for Egypt
- **WHEN** the squads are ingested
- **THEN** Egypt's 1934 squad has no entry for him

#### Scenario: One name for two players of a squad

- **GIVEN** the 2010 World Cup squad lines `14, PAK Nam Chol, DF, b. 1988/10/03` and `4, PAK Nam Chol, MF, b. 1985/07/02` for North Korea
- **WHEN** the squads are ingested
- **THEN** North Korea's 2010 squad has the entries `Pak Nam Chol (14)` and `Pak Nam Chol (4)`, two people

#### Scenario: A player of goals alone

- **GIVEN** box goals of the European Cup and the Cup Winners' Cup linked to Gerd Müller's article, and no squad entry with its QID
- **WHEN** a client GETs `/v1/players/{id}?expand=squads` with his UUID
- **THEN** the player is `Gerd Müller` with an empty `squads` list, and every one of those goals references him

### Requirement: Venue catalog

The system SHALL maintain a catalog of venues referenced by matches.

A venue has:

- a UUID
- a name
- a city and country

External identifiers for a venue are stored exclusively in `external_ref`. A venue read from a Wikipedia match box is identified by its stadium's Wikidata QID, one venue for one ground whatever its name, and takes its name, city and country from `seeds/venues.yaml`; a venue that already exists with that name and city takes the QID instead of a second venue being made.

Venue records are populated only where the source provides them. Matches MAY have a `null` venue reference.

#### Scenario: Venue from a tournament match line

- **GIVEN** a match line ending `@ Lusail Iconic Stadium, Lusail`
- **WHEN** sync runs
- **THEN** a venue named `Lusail Iconic Stadium` in city `Lusail` exists and the match references it
- **AND** a repeat sync reuses the same venue UUID (natural key `(name, city)`)

#### Scenario: Fetching a venue by ID

- **WHEN** a client GETs `/v1/venues/{id}`
- **THEN** the API responds 200 with the venue's record, or 404 with the standard error envelope when unknown

#### Scenario: Venue from a Dutch match box

- **GIVEN** a 2015-16 Feyenoord home box linking `[[Stadion Feijenoord|De Kuip]]` (Q330298), and the venue seed giving Q330298 the name `Stadion Feijenoord` in `Rotterdam`
- **WHEN** sync runs
- **THEN** the match references the venue `Stadion Feijenoord` in `Rotterdam`, with the external ref `wikidata` Q330298
- **AND** a repeat sync reuses the same venue UUID

### Requirement: Stable identifiers across sources

Every entity row SHALL be addressable by a server-generated UUID that is the sole canonical identifier for that entity. The system SHALL maintain an `external_ref` mapping that links each canonical UUID to zero or more identifiers in external sources.

No external source SHALL be privileged in the schema: `external_ref.source` is a freeform label (initially `wikidata`, `openfootball`; extensible without schema changes).

When player records are merged into one person, the person SHALL keep the oldest of their UUIDs, and every other UUID SHALL remain an alias of it: a lookup by an alias returns the person, with the surviving UUID as its `id`. Lists and filters SHALL accept only surviving UUIDs.

#### Scenario: Re-ingestion uses external refs to avoid duplicates

- **GIVEN** a team was previously ingested and has `external_ref(source=wikidata, source_id=Q8682)`
- **WHEN** the same team is encountered in a subsequent sync (from any source that supplies a known external ID)
- **THEN** the existing canonical UUID is reused, the row is updated in place rather than duplicated

#### Scenario: New source adds an external ID to an existing entity

- **GIVEN** a team already exists with `external_ref(source=wikidata, source_id=Q8682)`
- **WHEN** ingestion from Open Football encounters `Real Madrid CF`, listed as an alias of that team in `seeds/teams.yaml`
- **THEN** an `external_ref(source=openfootball, source_id="Real Madrid CF")` row exists pointing at the same canonical UUID
- **AND** no new team row is created

#### Scenario: Lookup by a merged player's old UUID

- **GIVEN** two player records, `A` (older) and `B`, merged into one person
- **WHEN** a client GETs `/v1/players/{B}`, or queries GraphQL `player(id: B)`
- **THEN** the response is the person, with `id` `A`

### Requirement: Coach catalog

The system SHALL maintain a catalog of coaches, created **only** from the coach lines of pinned Wikipedia squad articles. A coach is a person with at least one coaching entry, and the same person, with the same UUID, as the player they were when both roles link the same QID. A coach has a UUID, a `display_name`, an optional `wikidata_id`, and a `coaching` list in season order with the team, season, role (`HEAD_COACH` or `CARETAKER`) and listed name.

#### Scenario: A coach who was a player

- **GIVEN** Didier Deschamps, a France player in 1998 and France's coach in 2018
- **WHEN** a client GETs `/v1/coaches/{id}` with his player UUID
- **THEN** the response is the coach with that same `id`, whose `coaching` lists France 2014, 2018, 2022 and 2026

### Requirement: Coach endpoints

`GET /v1/coaches` SHALL list coaches, filtered by `team_id` and `season_id` together or by `competition_id`, each person once. `GET /v1/coaches/{id}` SHALL return one, resolving a merged-away UUID as for players. Coach coverage is complete for the seasons whose squads have a pinned Wikipedia article and none for the others, in the same `coverage` field as players.

#### Scenario: Coaches of a team-season

- **WHEN** a client GETs `/v1/coaches?team_id={argentina}&season_id={world-cup-1930}`
- **THEN** the API responds 200 with Francisco Olazar and Juan José Tramutola, each with a `coaching` item for Argentina 1930 with role `HEAD_COACH`

#### Scenario: No coaches for a league season

- **WHEN** a client GETs `/v1/coaches?team_id={real-madrid}&season_id={la-liga-2024-25}`
- **THEN** the API responds 200 with an empty list and `coverage` `coaches: "none"`

### Requirement: Players coverage of squads from line-ups

A season's `players` coverage SHALL be `full` when its squads come from squad files or a squads article, `appeared` when they come from its line-ups (ingestion: Squads from line-ups) or from its line-up templates (ingestion: Squads from line-up templates), and `none` otherwise. With `appeared`, a team-season's players are those who appeared in the matches whose line-ups the season stores; players registered who never appeared aren't listed.

#### Scenario: Squad of the players who appeared

- **WHEN** a client GETs `/v1/players?team_id={liverpool}&season_id={premier-league-2025-26}`
- **THEN** the list has the players named in Liverpool's 2025-26 line-ups, substitutions and cards
- **AND** `coverage.players` is `appeared`

#### Scenario: Squad of a final's players

- **WHEN** a client GETs `/v1/players?team_id={liverpool}&season_id={champions-league-2018-19}`
- **THEN** the list has the players of Liverpool's line-up in the final
- **AND** `coverage.players` is `appeared` and `coverage.lineups` is `partial`

### Requirement: Players of goals alone

`GET /v1/players/{id}` and GraphQL `player(id:)` SHALL answer for a person a goal references, also when no squad lists them, with empty `squads`. A person who neither played nor scored SHALL NOT be a player.

#### Scenario: A scorer without squads

- **GIVEN** a person referenced by goals only
- **WHEN** a client GETs `/v1/players/{id}?expand=squads`
- **THEN** the API responds 200 with the player and `squads` `[]`
