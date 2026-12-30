## MODIFIED Requirements

### Requirement: Season source

Every season SHALL name its source. The source gives the publisher (`openfootball` or `Wikipedia`), the license as an SPDX identifier (`CC0-1.0` or `CC-BY-SA-4.0`) and the pages it was read from. Each page has a URL, and for Wikipedia the URL names the exact revision read, on the wiki it was read from. The source SHALL also list, in `also`, every other source parts of the season come from: each with its part (`scorers`, `players` or `lineups`), publisher, license and pages. The source SHALL be served on the season in REST and GraphQL.

#### Scenario: Season from openfootball

- **GIVEN** Champions League 2011-12, synced from openfootball
- **WHEN** a client GETs the season
- **THEN** its source has publisher `openfootball` and license `CC0-1.0`
- **AND** its pages link the openfootball file it was read from

#### Scenario: Season from Wikipedia

- **GIVEN** European Cup 1955-56, synced from the article `1955–56 European Cup` pinned to a revision
- **WHEN** a client GETs the season
- **THEN** its source has publisher `Wikipedia` and license `CC-BY-SA-4.0`
- **AND** its pages link that article at that revision (`…/w/index.php?oldid=<revision>`)

#### Scenario: Season from another language's Wikipedia

- **GIVEN** Argentine Primera División 1931, synced from Spanish Wikipedia's `Campeonato de Primera División 1931 (Argentina)` pinned to a revision
- **WHEN** a client GETs the season
- **THEN** its source has publisher `Wikipedia` and license `CC-BY-SA-4.0`
- **AND** its pages link `https://es.wikipedia.org/w/index.php?oldid=<revision>`

#### Scenario: Pin moved

- **GIVEN** a Wikipedia season whose pin moves to a newer revision
- **WHEN** the sync runs
- **THEN** the season's source links the new revision

#### Scenario: Scorers from Wikipedia

- **GIVEN** Champions League 2015-16, synced from openfootball, some of whose matches took their goals from pinned match boxes
- **WHEN** a client GETs the season
- **THEN** its source's `also` has part `scorers`, publisher `Wikipedia`, license `CC-BY-SA-4.0` and the pinned pages

#### Scenario: Players from Wikipedia

- **GIVEN** World Cup 2018, whose squads take players' names from a pinned Wikipedia squads article
- **WHEN** a client GETs the season
- **THEN** its source's `also` has part `players` linking that article at its revision

#### Scenario: Line-ups from German Wikipedia

- **GIVEN** Euro 2016, some of whose matches took their line-ups from pinned German Wikipedia pages
- **WHEN** a client GETs the season
- **THEN** its source's `also` has part `lineups`, publisher `Wikipedia`, license `CC-BY-SA-4.0` and pages linking `https://de.wikipedia.org/w/index.php?oldid=<revision>`

#### Scenario: Goals file on a Wikipedia season

- **GIVEN** Bundesliga 2009-10, read from Italian Wikipedia, whose matches took goals from `deutschland/openliga/2009-10_de.1.txt`
- **WHEN** a client GETs the season
- **THEN** its source's `also` has part `scorers`, publisher `openfootball`, license `CC0-1.0` and a GitHub link to that file
