## MODIFIED Requirements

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
