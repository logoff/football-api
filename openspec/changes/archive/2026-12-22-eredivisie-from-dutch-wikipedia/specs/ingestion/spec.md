## ADDED Requirements

### Requirement: Box leagues

A league season seeded with `wikipedia_layout: boxes` SHALL read every `{{Footballbox2}}` on its pinned pages from the template's parameters, footnotes dropped: its clubs from the articles `team1` and `team2` link, its date in Dutch, its local kickoff time in the season's `tz`, its score, scorers, attendance and referee. Any score that isn't `N – N`, and isn't one of those below, SHALL fail the season.

#### Scenario: Box with its details

- **GIVEN** the box `8 augustus 2015`, `20:45`, `[[Feyenoord]]`, `3 – 2`, `[[FC Utrecht]]`, attendance `47.500`, referee `[[Kevin Blom|Blom]]`, in a season seeded with `tz: Europe/Amsterdam`
- **WHEN** the season is synced
- **THEN** Feyenoord v FC Utrecht is 3–2, kicking off at 18:45 UTC on 8 August 2015, with attendance 47500 and referee Kevin Blom

### Requirement: Box rounds

A box under `Speelronde N` or `Inhaalronde N` SHALL be on matchday N; under another heading it SHALL take the label the season's `rounds` gives, or fail the season. A box whose score reads `Afgelast` or `Uitgesteld` SHALL be no match, and a later box with its clubs SHALL follow, or the season fails. A box whose score reads `Gestaakt` or `Gest.`, or that `wikipedia_abandoned` names, SHALL be a `CANCELLED` match without a score.

#### Scenario: Match called off and played later

- **GIVEN** Ajax v PSV under `Speelronde 1` reading `Afgelast`, and again under `Inhaalronde 1` reading `2 – 1` on 2 October
- **WHEN** the season is read
- **THEN** the season has one Ajax v PSV, 2–1 on matchday 1, dated 2 October

#### Scenario: Abandoned match and its remainder

- **GIVEN** Go Ahead Eagles v Heracles Almelo 2013-14 under `Speelronde 12` reading `Gestaakt 19' (0 – 0)` on 3 November, and under `Inhaalronde 12` reading `1 – 1` on 4 December
- **WHEN** the season is synced
- **THEN** it has a `CANCELLED` match on 3 November without a score, then the 1–1 on 4 December, both on matchday 12

#### Scenario: Score in italics

- **GIVEN** a box whose score reads `''0 – 0''`, not named in `wikipedia_abandoned`
- **WHEN** the season is read
- **THEN** it fails, naming the box and its score

#### Scenario: Replays under a heading without a matchday

- **GIVEN** the Eredivisie 1999-00, whose page lists replays from several rounds under a bare `Inhaalronde`, seeded with `rounds: {"Inhaalronde": "League"}`
- **WHEN** the season is synced
- **THEN** those twelve matches are `LEAGUE` matches without a matchday

### Requirement: Box scorers

A box's `goals1` and `goals2` SHALL give one scorer a line, named by the article the line links without a disambiguation, or by its plain text, with `{{goal|…}}` alternating minutes and notes: `pen.` or `p` a penalty, `e.d.` or `o.g.` an own goal, `–` or nothing an unknown minute. A line naming no scorer SHALL list no goal. A box SHALL list its goals only when each side has as many as the score.

#### Scenario: Minutes and notes

- **GIVEN** a home line `[[Dirk Kuijt]] {{goal|81|pen.|90+2}}` and an away line `{{goal|74||90+6|p}} [[Sébastien Haller (voetballer)|Haller]]`
- **WHEN** the box is read
- **THEN** Dirk Kuijt scores a penalty at 81 and a goal at 90+2, and Sébastien Haller a goal at 74 and a penalty at 90+6

#### Scenario: Goal icon without a scorer

- **GIVEN** a 1–0 box whose home goals read `{{goal|}}`
- **WHEN** the box is read
- **THEN** it lists no goals, so its season keeps no scorers

## MODIFIED Requirements

### Requirement: Scorer coverage of a Wikipedia season

A season read from Wikipedia SHALL keep the scorers of its boxes only when every match played that isn't awarded lists them; otherwise no match SHALL keep any, and its `scorers` coverage SHALL be `none`. A match that keeps no scorers SHALL have no goals stored, including any an earlier sync stored. When copies of a match are merged, the scorers SHALL come from the first copy that lists them.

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
