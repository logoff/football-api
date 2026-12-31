## MODIFIED Requirements

### Requirement: Season catalog

The system SHALL track one or more seasons per competition. Each season has:

- a reference to its competition
- a label (e.g. `2024-25`, `2022`)
- a start and end date, null for a season whose matches have no dates
- a status: `SCHEDULED`, `IN_PROGRESS`, `COMPLETED`

The seasons ingested for each competition are those listed in its seed. The five domestic leagues list every season their source provides: Premier League 1992-93, Bundesliga 1963-64 (up to 2009-10 from Italian Wikipedia, with match dates), La Liga 1929 (1929 and 1929-30 from Spanish Wikipedia's match lists, with match dates; then up to 2011-12 from English Wikipedia), Serie A 1929-30 (up to 2012-13 from Italian Wikipedia, with match dates, without 1945-46) and Ligue 1 1932-33 (Division 1 until 2001-02; up to 2013-14 from English Wikipedia, without the war years 1939-45), each up to 2026-27. The Football League First Division, the English top flight before the Premier League, lists 1888-89 to 1991-92 without the war years 1915-19 and 1939-46: up to 1892-93 from openfootball, then from English Wikipedia without match dates. The Eredivisie lists 1956-57 to 2026-27, up to 2017-18 from Wikipedia: from Dutch Wikipedia's match boxes, with match dates, in the seasons whose boxes have no more wrong scores than the source they would replace and whose dates agree with Italian Wikipedia's where it gives them, from 2010-11 with kickoff times, attendances, referees and scorers; otherwise from Italian Wikipedia with match dates where its tables agree with English Wikipedia's grid in every score, otherwise from English Wikipedia's grid, with the match dates of the Dutch boxes in 1959-60 and 1961-62 and of the Italian tables in 1957-58, 2005-06 and 2006-07, and without in the others; then from openfootball. The Primeira Liga lists 1934-35 to 2026-27, up to 2017-18 from Wikipedia: 2017-18 from Italian Wikipedia's paired matchday tables, with match dates; the others without match dates, from Portuguese Wikipedia's results grids, except the seasons whose Portuguese grid is missing or has a score wrong that English Wikipedia's has right, which come from English Wikipedia's; then from openfootball. Campeonato Brasileiro Série A lists 2003, 2006, 2007 and 2009 to 2026, and the Argentine Primera División 1961, the Metropolitano championships of 1973, 1975, 1977, 1978 and 1981 to 1984, 2014, 2015, 2016-17 to 2019-20 and 2021 to 2024. Série A takes 2005 and 2008 from Portuguese Wikipedia's results grids, without match dates, and its other seasons up to 2017 from English Wikipedia's. The Primera División takes its seasons up to 2017-18 from Spanish Wikipedia's match lists, with dates and kickoff times where they give them, except 2015, from English Wikipedia's grid, and later seasons from openfootball. Segunda División lists every season its source provides in full, 2012-13 to 2024-25. The domestic cups list every completed season their source provides in full: FA Cup, EFL Cup and DFB-Pokal 2018-19 to 2024-25, Copa del Rey and Coppa Italia 2020-21 to 2024-25, and Coupe de France, KNVB Cup and Taça de Portugal 2024-25. Before those, they list every season English Wikipedia gives a complete bracket for, from its earliest complete round, read from its match boxes and results tables: FA Cup from 1871-72, EFL Cup from 1960-61, Copa del Rey from 1903, DFB-Pokal from 1952-53, Coppa Italia from 1922, Coupe de France from 1917-18, KNVB Cup from 1898-99 and Taça de Portugal from 1938-39. Some of those seasons hold only their final, when that's all the article gives. The Copa del Rey takes the 35 seasons whose Spanish Wikipedia article boxes its matches, and whose ties check, from that article instead, with their dates and the scorers the boxes give, and from English Wikipedia only the rounds the Spanish article leaves out. The Coppa Italia takes the 50 seasons whose Italian Wikipedia article boxes every match from that article instead, with their dates and scorers: 1935-36 to 1942-43, 1958-59 to 1966-67, 1968-69 to 1989-90, 1995-96, 1997-98 to 2001-02 and 2003-04 to 2007-08. A round is kept only when every club in it has a Wikidata item or a team entry naming its article, and the KNVB Cup and Taça de Portugal list only the seasons that have an English Wikipedia article. The international competitions list every edition their source provides with a date for every match: UEFA Champions League 1955-56 to 2025-26 (the European Cup up to 1991-92; up to 2010-11 from English Wikipedia, see `season-sources`), UEFA Europa League 1971-72 to 2024-25 (the UEFA Cup up to 2008-09; up to 2019-20 from English Wikipedia), UEFA Cup Winners' Cup 1960-61 to 1998-99 (from English Wikipedia), UEFA Conference League 2021-22 to 2024-25, CONMEBOL Copa Libertadores 1960 to 2026 (up to 2011 from English Wikipedia, only 1960–1966, 1968, 1995, 1996 and 2007–2011, the editions whose every match has a dated match box), FIFA Club World Cup 2000 to 2025, FIFA World Cup 1930 to 2026, UEFA European Championship 1960 to 2024 (1984 and 1992 from English Wikipedia), CONMEBOL Copa América 1916 to 2024 (every edition up to 2019 from English Wikipedia, except 2011), CONMEBOL Copa Sudamericana 2012 to 2025 (2025 from English Wikipedia), and CAF Africa Cup of Nations 1957 to 2025 (from English Wikipedia). Editions in progress are included. The super cups list every official edition English Wikipedia has a match box for, each from English Wikipedia: UEFA Super Cup 1973 to 2025 (the European Super Cup up to 1994), FA Community Shield 1908 to 2025 (the FA Charity Shield up to 2001; without 1950 and 1961, which an FA XI played, and the editions without a match box), Supercopa de España 1982 to 2026, DFL-Supercup 1987 to 1996 and 2010 to 2025, Supercoppa Italiana 1988 to 2025-26, and Trophée des Champions 1995 to 2025.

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
- **AND** the seasons from 1930-31 to 2011-12 have no start or end date, and every one of their matches has a null kickoff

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
