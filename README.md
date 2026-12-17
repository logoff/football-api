# Football API

HTTP API for football (soccer) statistics, built from public-domain [openfootball](https://github.com/openfootball) data (CC0), English Wikipedia for older seasons (CC BY-SA 4.0), and Wikidata identifiers. See [Data sources and licenses](#data-sources-and-licenses).

## Quickstart

```sh
just up && just sync
curl localhost:8000/v1/competitions
```

`just up` builds and starts the API and PostgreSQL. `just sync` clones the openfootball repositories into `.cache/sources`, fetches the pinned Wikipedia revisions the first time, applies migrations, and loads everything. Interactive docs: <http://localhost:8000/docs>.

## GraphQL

The same data is served read-only at `/graphql`, with the same fields, filters and values as `/v1` (camelCase names, same UUIDs, enums and UTC timestamps). Objects link to each other, so one request can walk from a competition to its seasons, matches, teams and events. Open <http://localhost:8000/graphql> in a browser for the GraphiQL explorer; the schema is also committed as [`schema.graphql`](schema.graphql).

```graphql
{
  matches(stage: FINAL, first: 3) {
    edges {
      node {
        kickoffUtc
        season { label competition { name } }
        homeTeam { name }
        awayTeam { name }
        homeScore
        awayScore
        verification { status }
        scorers { name minute isPenalty }
      }
    }
    pageInfo { hasNextPage endCursor }
  }
}
```

```sh
curl -s localhost:8000/graphql -H 'Content-Type: application/json' \
  -d '{"query": "{ competitions(first: 3) { edges { node { name format } } } }"}'
```

- **Lists** are connections: `first` (default 50, at most 200) and `after` (a `pageInfo.endCursor`), in the same order and with the same cursors as REST.
- **Lookups** (`match(id:)`, `team(id:)`, …) return `null` for an unknown UUID.
- **Errors** carry a code in `extensions.code`, the same as REST's where REST has one (e.g. `invalid_cursor`). An error in one field leaves the rest of the data in place.
- **Limits.** A query is refused before it runs when it is more than 10 levels deep (`query_too_deep`; each level of fields counts, but a connection's `edges { node { … } }` adds none, so `competitions → seasons → matches → homeTeam { name }` is 5), uses more than 20 aliases (`too_many_aliases`), asks for more than 200 items in a list (`page_too_large`), or costs more than 50,000 (`query_too_costly`). Each refusal reports `measured` and `limit`. Introspection is exempt from the depth limit.
- **Cost** estimates how many objects a query can return: each object counts 1; a list counts its `first` (or 50) times what each item selects; event lists count a fixed size (line-up side 25, scorers 10, substitutions 12, cards 12). 200 matches with every relation, the largest page REST serves, cost 38,400.

## Container image

CI publishes the API image to GitHub Container Registry once type checks and tests pass:

| Trigger        | Tags                                     |
| -------------- | ---------------------------------------- |
| push to `main` | `main`, `sha-<commit>`                   |
| tag `v0.1.0`   | `0.1.0`, `0.1`, `latest`, `sha-<commit>` |

```sh
docker pull ghcr.io/logoff/football-api:latest
```

A version tag also creates a GitHub release whose notes list the image tags and the multi-arch digest.

By default the image runs migrations and then the API on port 8000. It needs `DATABASE_URL` (see the Security posture section before exposing it).

The same image can populate the database, e.g. from a scheduled job. Point `SOURCES_DIR` at a writable directory for the source checkouts:

```sh
docker run --rm -e DATABASE_URL=... -e SOURCES_DIR=/tmp/sources ghcr.io/logoff/football-api:latest \
  python -m football_api.sync --competition Q324867 --verify
```

The sync refuses to run until the API container has applied the migrations (exit code 3).

## Requirements

- [`uv`](https://docs.astral.sh/uv/)
- [`just`](https://github.com/casey/just), installed system-wide (`cargo install just`, `brew install just`, `apt install just`, …). All project tasks are `just` recipes; run `just` to list them.
- Docker with Compose
- `git` (sync clones the source repositories)

## Security posture

**v0.1 has no authentication.** The API is read-only and serves public-domain data, so the risk is abuse rather than disclosure.

- **Local and compose:** every published port binds to `127.0.0.1` only (`docker-compose.yml`). Keep it that way; the compose PostgreSQL password is a development default.
- **Public deployments:** put the API behind a reverse proxy that terminates TLS and enforces a per-client rate limit and a cap on concurrent requests. Route `/graphql` as well as `/v1`. A proxy counts requests, not what a GraphQL request costs; the [GraphQL limits](#graphql) cap that in the application. API keys and per-key limits are planned for a later gateway change.

## Data coverage

37 competitions. The five top domestic leagues have every season openfootball publishes, up to the one in progress, and Segunda División every complete one, each checked against Wikipedia (see [Verification](#verification)). The domestic cups have every complete season openfootball publishes, also checked against Wikipedia, and earlier seasons from Wikipedia: the FA Cup back to its first, 1871-72, the EFL Cup to its first, 1960-61, the Copa del Rey to 1903, the DFB-Pokal to its first, 1952-53, the Coppa Italia to its first, 1922, the Coupe de France to its first, 1917-18, the KNVB Cup to its first, 1898-99, and the Taça de Portugal to its first, 1938-39, in the seasons English Wikipedia has an article for. The international competitions have every edition openfootball publishes with a date for every match, including those in progress, also checked against Wikipedia. From Wikipedia, the Champions League also goes back to the first European Cup, 1955-56, the Europa League to the first UEFA Cup, 1971-72, the Copa Libertadores to its first, 1960, in the 15 editions up to 2011 that Wikipedia gives in full, La Liga to its first season, 1929, the Bundesliga to its first, 1963-64, Serie A to its first as a single league, 1929-30, Ligue 1 to the first professional Division 1, 1932-33, and the Copa América to the first South American Championship, 1916; the Cup Winners' Cup (1960-61 to 1998-99) and Euro 1984 and 1992, which openfootball lists partly without dates, come from Wikipedia too, as does Copa Sudamericana 2025, whose openfootball file is incomplete, and every Africa Cup of Nations, 1957 to 2025, every official UEFA Super Cup, 1973 to 2025, and every Intercontinental Cup, 1960 to 2004, with the super cups of the five leagues' countries, which openfootball doesn't have. The Football League First Division, the English top flight before the Premier League, has every season from 1888-89 to 1991-92: the first five from openfootball's archive, the rest from Wikipedia. The Eredivisie has every season from its first, 1956-57, and the Primeira Liga from its first, 1934-35: from Wikipedia up to 2017-18, then from openfootball. Campeonato Brasileiro Série A has 2003, 2006, 2007 and 2009 to 2017 from Wikipedia, then every season openfootball has, 2018 to 2026. The Argentine Primera División has 2014, 2015, 2016-17 and 2017-18 from Wikipedia, then 2018-19, 2019-20 and 2021 to 2024 from openfootball. Each competition has a `format`: `LEAGUE`, `CUP` (knockout open to the national pyramid), `LEAGUE_CUP` (knockout for league clubs only), `SUPER_CUP` or `TOURNAMENT` (a group or league phase, then knockouts).

| Competition                    | Format     | Seasons                  | Results | Verified           | Goal scorers       | Squads | Line-ups and cards |
| ------------------------------ | ---------- | ------------------------ | ------- | ------------------ | ------------------ | ------ | ------------------ |
| Premier League                 | LEAGUE     | 1992-93 to 2026-27 (35)  | ✅      | ✅                 | none               | none   | 2025-26            |
| Football League First Division | LEAGUE     | 1888-89 to 1991-92 (93)  | ✅      | 1888-89 to 1892-93 | none               | none   | none               |
| La Liga                        | LEAGUE     | 1929 to 2026-27 (96)     | ✅      | 2012-13 on         | none               | none   | 2025-26            |
| Segunda División               | LEAGUE     | 2012-13 to 2024-25 (13)  | ✅      | ✅                 | none               | none   | none               |
| Bundesliga                     | LEAGUE     | 1963-64 to 2026-27 (64)  | ✅      | 2010-11 on         | none               | none   | 2025-26            |
| Serie A                        | LEAGUE     | 1929-30 to 2026-27 (95)  | ✅      | 2013-14 on         | none               | none   | 2025-26            |
| Ligue 1                        | LEAGUE     | 1932-33 to 2026-27 (89)  | ✅      | 2014-15 on         | none               | none   | 2025-26            |
| Eredivisie                     | LEAGUE     | 1956-57 to 2026-27 (71)  | ✅      | 2018-19 on         | none               | none   | none               |
| Primeira Liga                  | LEAGUE     | 1934-35 to 2026-27 (93)  | ✅      | 2018-19 on         | none               | none   | none               |
| Campeonato Brasileiro Série A  | LEAGUE     | 2003 to 2026 (21)        | ✅      | 2018 on            | none               | none   | none               |
| Argentine Primera División     | LEAGUE     | 2014 to 2024 (10)        | ✅      | 2018-19 on         | none               | none   | none               |
| FA Cup                         | CUP        | 1871-72 to 2024-25 (141) | ✅      | 2018-19 on         | 3 seasons          | none   | none               |
| EFL Cup                        | LEAGUE_CUP | 1960-61 to 2024-25 (65)  | ✅      | 2018-19 on         | 1998-99            | none   | none               |
| Copa del Rey                   | CUP        | 1903 to 2024-25 (118)    | ✅      | 2020-21 on         | 21 seasons         | none   | none               |
| DFB-Pokal                      | CUP        | 1952-53 to 2024-25 (73)  | ✅      | 2018-19 on         | 38 seasons         | none   | none               |
| Coppa Italia                   | CUP        | 1922 to 2024-25 (75)     | ✅      | 2020-21 on         | 26 seasons         | none   | none               |
| Coupe de France                | CUP        | 1917-18 to 2024-25 (69)  | ✅      | 2024-25            | 3 seasons          | none   | none               |
| KNVB Cup                       | CUP        | 1898-99 to 2024-25 (60)  | ✅      | 2024-25            | 37 seasons         | none   | none               |
| Taça de Portugal               | CUP        | 1938-39 to 2024-25 (52)  | ✅      | 2024-25            | none               | none   | none               |
| FA Community Shield            | SUPER_CUP  | 1908 to 2025 (94)        | ✅      | none               | all but 3          | none   | none               |
| Supercopa de España            | SUPER_CUP  | 1982 to 2026 (40)        | ✅      | none               | ✅                 | none   | none               |
| DFL-Supercup                   | SUPER_CUP  | 1987 to 2025 (26)        | ✅      | none               | ✅                 | none   | none               |
| Supercoppa Italiana            | SUPER_CUP  | 1988 to 2025-26 (38)     | ✅      | none               | ✅                 | none   | none               |
| Trophée des Champions          | SUPER_CUP  | 1995 to 2025 (30)        | ✅      | none               | ✅                 | none   | none               |
| UEFA Champions League          | TOURNAMENT | 1955-56 to 2025-26 (71)  | ✅      | 2011-12 on         | 1955-56 to 2010-11 | none   | none               |
| UEFA Europa League             | TOURNAMENT | 1971-72 to 2024-25 (54)  | ✅      | 2020-21 on         | 1971-72 to 2019-20 | none   | none               |
| UEFA Conference League         | TOURNAMENT | 2021-22 to 2024-25 (4)   | ✅      | ✅                 | none               | none   | none               |
| UEFA Cup Winners' Cup          | TOURNAMENT | 1960-61 to 1998-99 (39)  | ✅      | none               | all but 2          | none   | none               |
| UEFA Super Cup                 | SUPER_CUP  | 1973 to 2025 (50)        | ✅      | none               | ✅                 | none   | none               |
| Intercontinental Cup           | SUPER_CUP  | 1960 to 2004 (43)        | ✅      | none               | ✅                 | none   | none               |
| CONMEBOL Copa Libertadores     | TOURNAMENT | 1960 to 2026 (30)        | ✅      | 2012 on            | 10 to 2011         | none   | none               |
| CONMEBOL Copa Sudamericana     | TOURNAMENT | 2012 to 2025 (14)        | ✅      | 2012 to 2024       | 2025               | none   | none               |
| FIFA Club World Cup            | TOURNAMENT | 2000 to 2025 (21)        | ✅      | ✅                 | most               | ✅     | ✅                 |
| FIFA World Cup                 | TOURNAMENT | 1930 to 2026 (23)        | ✅      | ✅                 | ✅                 | ✅     | ✅                 |
| UEFA European Championship     | TOURNAMENT | 1960 to 2024 (17)        | ✅      | all but 1984, 1992 | all but 2012, 2016 | ✅     | none               |
| CONMEBOL Copa América          | TOURNAMENT | 1916 to 2024 (48)        | ✅      | 2011, 2021, 2024   | all but 1949, 2011 | ✅     | none               |
| CAF Africa Cup of Nations      | TOURNAMENT | 1957 to 2025 (35)        | ✅      | none               | ✅                 | ✅     | none               |

The super cups come from the match boxes of English Wikipedia's edition articles, each pinned to a revision. Their seasons are labelled as those articles are: by year, so the UEFA Super Cup's `1973` was played in January 1974, or by season, as the Supercoppa Italiana's `2024-25` is. Finals, their legs and replays have stage `FINAL`, and the semi-finals of the four-team editions (Supercopa de España from 2020, Supercoppa Italiana from 2023, DFL-Supercup 1991) have stage `SF`. The UEFA Super Cup wasn't played in 1974, 1981 and 1985, and the unofficial 1972 edition isn't included. The Intercontinental Cup, between the champions of Europe and South America, wasn't played in 1975 and 1978. Its two-legged editions until 1979 have their play-offs (1961, 1963, 1964, 1967) at stage `FINAL` too, and its `1974`, `1977` and `1979` editions were played partly or wholly the next year. The Community Shield, the FA Charity Shield until 2001, leaves out 1950 and 1961, which an FA XI played, and the early editions without a match box. Until 1993 a drawn shield was shared, except in 1974, so those finals are draws with no winner. The 1908 replay is a second match (`occurrence` 2). The DFL-Supercup has the DFB's 1987 to 1996 editions and the DFL's from 2010, without the unofficial 2008 and 2009 matches.

Euro 2020, played in 2021, has the season label `2021`. The Club World Cup's placement match has stage `FIFTH_PLACE`. The 1950 World Cup's final round was a round robin of four, so its matches are `GROUP` in a second group stage, with a table; the 2026 third-place match, which FIFA calls the Bronze final, is `THIRD_PLACE`.

Cups start where the source does: the FA Cup at Round 1 (the first round proper), the Coupe de France at round 7. Numbered cup rounds have stage `ROUND` with the round's number in `matchday`, and a preliminary round that is part of the competition proper has stage `PRELIMINARY`; clients that switch over `stage` should expect both. A pairing played again with the same home team in the same round (FA Cup 2023-24: Scarborough Athletic v Forest Green Rovers, drawn and then replayed at Scarborough after a voided replay) is two matches with `occurrence` 1 and 2.

Before openfootball, the cups come from English Wikipedia's season articles and their non-qualifying sub-articles, each pinned to a revision. They're read from the articles' match boxes and their **results tables**, such as `Home team | Score | Away team | Date` with replay rows, or two-legged `Team 1 | Agg. | Team 2 | 1st leg | 2nd leg` rows. A season starts at the earliest round from which its bracket is complete: every tie of a round leaves exactly one of its clubs in the next round, and sync checks this. Matches from tables without a date column have no date. Rounds keep their stages: the FA Cup's `Sixth round proper` is `ROUND` 6, and replays keep their round.

- **FA Cup:** 134 seasons, 1871-72 to 2017-18, with 14,923 matches. Most are complete from the first round proper, and a few early ones only from a later round. 1880-81 and 1923-24 aren't included, because their articles don't place the final under a round heading, and neither is 1939-40, which was abandoned. No cup was played in 1915-19 and 1940-45.
- **EFL Cup:** the Football League Cup's 58 seasons, 1960-61 to 2017-18, with 5,906 matches, most from the first round.
- **Copa del Rey:** 113 seasons, 1903 to 2019-20, with 4,970 matches, 3,275 of them without a date. The Copa del Generalísimo (1939-1976) and the Copa del Presidente de la República (1932-1936) are the same competition. Many seasons start at the round of 16 or later, where the article's earlier rounds are empty or list amateur clubs without an English article. 1903 (a round robin of three) isn't included, and neither are 1910 and 1913, whose articles combine two rival cups.
- **DFB-Pokal:** 66 seasons, 1952-53 to 2017-18, with 1,267 matches, all dated. 26 seasons hold only the final, because that's all their articles give: 1952-53 to 1954-55, 1961-62, 1962-63, 1968-69 to 1970-71, 1972-73 to 1975-76, 1977-78 to 1982-83, 1985-86, 1986-87, 1988-89 to 1990-91, 2004-05, 2006-07 and 2007-08.
- **Coppa Italia:** 70 seasons, 1922 to 2019-20, with 2,023 matches, 976 of them without a date. Where a season had group stages, it starts after them. The Serie B and Serie C elimination rounds of 1935-36 to 1942-43, and the intermediate round of 1962-63 to 1966-67, are left out. 22 seasons hold only the final, one match or two legs: 1935-36, 1936-37, 1942-43, 1970-71 to 1977-78, 1984-85, 1985-86, 1990-91 and 2000-01 to 2007-08. 1967-68, played in groups by division, and 1996-97, whose final isn't under a round heading, aren't included. Some articles link Venezia to its futsal namesake; those seasons map it to Venezia FC.
- **Coupe de France:** the 68 seasons from 1917-18 to 2023-24 that have an English article, with 1,789 matches, 1,188 of them without a date. Most start at the round of 32 or 16, or at round 7, where the professional clubs enter. The round of 64 is `ROUND` 9, as in openfootball's 2024-25. Ties with overseas clubs, which some articles list apart, stay in their round. Regional sub-articles (rounds 1 to 6) aren't read, and 2020-21, played in separate amateur and professional paths, isn't included.
- **KNVB Cup:** the 59 seasons from 1898-99 to 2023-24 that have an English article, with 873 matches, 272 of them without a date. There are none for 1903-04 to 1968-69, and those for 1970-71 to 2006-07 give only the final, except 2004-05, which gives the semi-finals too. Recent seasons start at the first round, or at a later round where an earlier one has a club without a Wikidata item. Two articles have a club playing itself: 1900-01 (`RAP Amsterdam v RAP Amsterdam`, a semi-final) keeps only the final, and 2008-09 (`PSV Eindhoven v PSV Eindhoven`, second round) starts at the third round. 2024-25 is openfootball's, from its two preliminary rounds, which the file names `1. Vorrunde` and `2. Vorrunde`; seven of its amateur clubs have no Wikidata item and are known only by their openfootball name.
- **Taça de Portugal:** the 51 seasons from 1938-39 to 2023-24 that have an English article, with 957 matches, 328 of them without a date. There are none for 1946-47, 1948-49 to 1961-62, 1969-70 to 1981-82 and 1983-84 to 1989-90. Most seasons start at the last 32 or 16, because the earlier rounds have regional amateur clubs without a Wikidata item, or ties whose winner the article doesn't show in the next round. The 1960s seasons include the champions of Angola, Mozambique, Cape Verde and Guinea-Bissau. 2011-12 starts at the quarter-finals, because its article links the Madeiran C.D. Ribeira Brava to the Cape Verdean club of that name. 2024-25 is openfootball's, from its second round; nine of its amateur clubs have no Wikidata item and are known only by their openfootball name.

The Premier League's 1992-93 to 1997-98 and 1999-00 seasons have dates but no kickoff times in the source; their `kickoff_utc` is midnight UTC on the match date.

A match whose source gives no date at all has `kickoff_utc: null` (`kickoffUtc` in GraphQL). No date is estimated for it. Listings put these matches after every dated one, in a stable order, and the `from` and `to` filters leave them out. Their season's `starts_on` and `ends_on` cover only its dated matches, so they are null when the season has none.

Segunda División 2025-26 is not included: openfootball stopped updating it after 131 of its 462 results. The promotion play-offs aren't in the source, and in 2024-25 the source is missing 9 last-day results. English Wikipedia redirects UE Llagostera (2014-15 and 2015-16) to its successor club's article, so its matches and those seasons' tables can't be verified.

The Champions League's 1955-56 to 2010-11 seasons, the European Cup until 1991-92, come from the match boxes of English Wikipedia's season articles and their group and knockout sub-articles, each pinned to a revision (see [Data sources and licenses](#data-sources-and-licenses)). Up to 1993-94 every round is included, since all of them were the competition proper; from 1994-95 the qualifying rounds are left out, as they are from 2011-12. These matches have dates but no kickoff times (`kickoff_utc` is midnight UTC). A replay or play-off has the stage of its tie. Four ties a club withdrew from or was expelled from, such as Linfield v Vorwärts Berlin in 1961-62, are listed as `CANCELLED` without a score. These seasons aren't verified: Wikipedia is their source, so it can't also be their check.

The Europa League's 1971-72 to 2019-20 seasons (the UEFA Cup until 2008-09) and every Cup Winners' Cup season, 1960-61 to 1998-99, come from the match boxes of English Wikipedia's season articles and their round sub-articles, each pinned to a revision, as the European Cup does. The scope is the same as the Champions League's: every round up to 1993-94, and from 1994-95 no qualifying or preliminary rounds. These matches have dates but no kickoff times. Six UEFA Cup ties a club withdrew from, such as Rapid Wien v Vllaznia in 1971-72, and three group matches that weren't played are `CANCELLED` without a score. The UEFA Cup's groups of five (2004-05 to 2008-09) were played once, so each team has four matches. These seasons aren't verified, but every computed group table matches Wikipedia's (172 of 172).

Euro 1984 and 1992 and the Copa América from 1916 to 2019 come from the match boxes of English Wikipedia's tournament articles and their group, knockout and final sub-articles, each pinned to a revision, as the European Cup does. That's every edition CONMEBOL counts, the extra championships included, with the two of 1959 labelled `1959 Argentina` and `1959 Ecuador`. Only the final tournament is included, so not 1967's qualifying round. These matches have dates but no kickoff times. Up to 1967 each Copa América was one round robin, stored as a single `GROUP` with no group name. Its table ranks on points alone, with level teams marked `tied`: a tie for the title was settled by a play-off (1919, 1922, 1937, 1949, 1953), which stays out of the table. Argentina v Uruguay on 16 July 1916 was abandoned after crowd trouble and replayed the next day, so it's `CANCELLED` without a score. These seasons aren't verified, but every computed group table matches Wikipedia's (82 of 82).

The Copa Libertadores' editions up to 2011 come from the match boxes of English Wikipedia's tournament articles and their stage and final sub-articles, each pinned to a revision; 2012 onwards come from openfootball and are verified against Wikipedia. Only the 15 editions whose every match has a dated box are included: 1960 to 1966, 1968, 1995, 1996 and 2007 to 2011. These matches have dates but no kickoff times. Rounds are stored as the articles head them, so the two-club ties of 1960's first round and of 1962 to 1965's semi-finals keep their `Group` names. 1966's semi-final round and 1968's second round were round robins, stored as a second group stage. 2007 to 2011's first stage is `ROUND` 1, as in openfootball's 2012 file. Three group matches weren't played (Botafogo v Millonarios in 1963, Millonarios v Independiente in 1964, Deportivo Galicia v Peñarol in 1965), so they're `CANCELLED` without a score. These seasons aren't verified.

The Copa Sudamericana's 2012 to 2024 editions come from openfootball and are verified against Wikipedia. 2025 comes from the match boxes of English Wikipedia's tournament article and its stage sub-articles, each pinned to a revision; its first stage is `PRELIMINARY`, as in 2021–2024. These matches have dates but no kickoff times. The 2016 final wasn't played after Chapecoense's air disaster, so its two legs are `CANCELLED` without a score. 2002 to 2011 aren't included: Wikipedia gives most of their rounds as bracket tables, without match boxes. 2025 isn't verified, but every computed group table matches Wikipedia's (8 of 8).

Every Africa Cup of Nations, 1957 to 2025, comes from the match boxes of English Wikipedia's tournament articles and their group, knockout and final sub-articles, each pinned to a revision. Only the final tournament is included. Seasons are labelled by the edition's name, as CAF gives it, so the 2021 edition, played in January and February 2022, is `2021`. These matches have dates but no kickoff times. 1959 was one round robin of three, stored as a single `GROUP` with no group name, and 1976's final round was a round robin of four, a second group stage. The 1974 final was replayed, so it has two `FINAL` matches. Ethiopia v South Africa in 1957 (South Africa disqualified) and Togo's three matches in 2010 (withdrawn) are `CANCELLED` without a score. The 1978 third-place match, abandoned when Tunisia walked off, is awarded to Nigeria. These seasons aren't verified, but every computed group table matches Wikipedia's (110 of 110).

The Football League First Division's 1893-94 to 1991-92 seasons come from the results grids of English Wikipedia's season articles, as La Liga's older seasons do, so their 37,346 matches have no dates. Most of those articles cover the whole Football League, and only the First Division's grid is read. 1888-89 to 1892-93 come from openfootball's archive, with dates, and are verified against the grids. The war years 1915-16 to 1918-19 and 1939-40 to 1945-46 weren't championships (1939-40 was abandoned after three matchdays). The final tables match Wikipedia's in 88 of 93 seasons, with Sunderland's 1890-91 deduction and Arsenal's and Manchester United's in 1990-91 in `seeds/standings.yaml`. The other five differ because Wikipedia disagrees with itself: in 1926-27 the grid has Arsenal 8–2 West Ham, which the article's own table counts as a draw, and in 1888-89, 1963-64, 1967-68 and 1969-70 one goal of one match differs between grid and table. Those scores are stored as the grids give them.

The Bundesliga's 1963-64 to 2009-10 seasons come from Wikipedia's results grids too, so their 14,324 matches have no dates. The final tables match Wikipedia's in 46 of 47 seasons, with the licensing deductions of Dynamo Dresden (1993-94), Eintracht Frankfurt (1999-00) and 1. FC Kaiserslautern (2003-04) in `seeds/standings.yaml`. In 1979-80, Kaiserslautern and VfB Stuttgart finished level on points and goals, and the article's grid and table swap their wins and draws.

Serie A's 1929-30 to 2012-13 seasons come from Wikipedia's results grids, without dates (23,956 matches). 1943-44 to 1945-46 aren't included: there was no championship in 1943-45, and 1945-46 was played in northern and southern groups. Until 2004-05, teams level on points share their position (`tied`), as they did in Italy, with play-offs settling the title and relegation. The deductions of the Totonero (1980 and 1986), Calciopoli (2005-06 and 2006-07) and the 2011-13 betting cases, among others, are in `seeds/standings.yaml`, which also places at the bottom the teams a sporting judge relegated whatever their points (`last`): Genoa 1959-60, Hellas Verona 1973-74, AC Milan and Lazio 1979-80, and Juventus 2005-06. The final tables then match Wikipedia's in 74 of 81 seasons. The other seven are Wikipedia disagreeing with itself: in 1929-30, 1930-31, 1948-49, 1964-65, 1965-66 and 1993-94 the article's grid and table don't add up to the same totals, and in 1959-60 the table gives Genoa no points for its 4 wins and 10 draws.

Ligue 1's 1932-33 to 2013-14 seasons, Division 1 until 2001-02, come from Wikipedia's results grids, without dates (26,229 matches). 1939-40 to 1944-45 weren't championships. 1932-33 was played in two groups, and the final between their winners, Olympique Lillois 4–3 AS Cannes, comes from the article's match box. Wins were worth two points until 1993-94, except in 1988-89, which gave three. A bonus point went for scoring three goals or more in a match in 1973-74, and for a win by three or more in 1974-75 and 1975-76. Ties were broken by goal average until 1961-62, when Reims took the title from Racing on it, and by goal difference afterwards. AC Ajaccio's 2012-13 deduction is in `seeds/standings.yaml`. Two grid cells are empty, so those matches are `CANCELLED`: Nancy v Monaco in 1955-56, and Valenciennes v Marseille in 1992-93, the match at the heart of that season's bribery scandal. The final tables match Wikipedia's in 49 of 76 seasons. In the other 27, the article's grid and table don't add up to the same totals: usually one score, but in 1938-39 nearly every club's line, and in 2006-07 eleven of them. Also, in 1953-54 Wikipedia ranks FC Metz above FC Nancy on 30 points, though Nancy's goal average is better.

The Eredivisie's 1956-57 to 2017-18 seasons come from Wikipedia's results grids, without dates (18,708 matches). Some rows link the article of the club a later merger formed. Those rows take their own club's QID from the season seed, so that one club is one team across seasons: Fortuna '54 and Sittardia, which merged into Fortuna Sittard in 1968, and DOS and Elinkwijk, which merged into FC Utrecht in 1970. Others link the wrong article: Holland Sport (`SVV Scheveningen` and `ADO Den Haag`), NEC in 1967-68 (a company) and Den Bosch in 2004-05 (the city). Clubs that only changed their name, such as GVAV (FC Groningen) and DS '79 (FC Dordrecht), are one team under their current name. Wins were worth two points until 1994-95. The deductions of NAC Breda (2010-11), FC Twente (2014-15 and 2015-16) and Vitesse (2023-24) are in `seeds/standings.yaml`. The final tables match Wikipedia's in 45 of 71 seasons:

- **Not compared:** 1956-57 to 1970-71, where Wikipedia's tables link the merged clubs' later articles, and 2000-01, whose article the check finds no matching table in.
- **Grid and table disagree:** 1995-96, 1999-00, 2005-06 and 2006-07. In 1999-00 the grid leaves two cells empty, so Twente v Utrecht and Feyenoord v AZ are `CANCELLED`. In 2005-06 the grid and table differ for 12 clubs.
- **One goal:** in 2023-24, openfootball has NEC 1–2 Vitesse and Vitesse 0–3 NEC. Wikipedia's table counts one more goal: for Vitesse, and against NEC.

The Primeira Liga's 1934-35 to 2017-18 seasons, the Campeonato da Liga until 1937-38 and the Primeira Divisão until 1998-99, come from Wikipedia's results grids, without dates (18,530 matches). In 1934-35 the União Lisboa row links Atlético, which a 1942 merger formed, so the season seed gives it its own club, União Foot-Ball Lisboa. Wins were worth two points until 1994-95. Ties are broken head-to-head, then by goal difference and goals scored. From 2001-02 the head-to-head games' away goals come before overall goal difference: 2014-15, 2017-18 and 2018-19 need it. FC Porto's 2007-08 deduction (Apito Final) and Belenenses' that season are in `seeds/standings.yaml`. The final tables match Wikipedia's in 67 of 93 seasons:

- **Not compared:** 1934-35, whose table links Atlético, and 2000-01, where the check finds no matching table.
- **Other ranking:** 1944-45, 1974-75, 1979-80, 1985-86 and 1998-99 are ordered by goal difference, not head-to-head.
- **Grid and table disagree:** in the other seasons, usually by a score or two. The 1986-87 grid leaves Braga v Benfica empty, so it is `CANCELLED`.
- **Porto 2007-08:** Wikipedia's table leaves out the six-point deduction.
- **2025-26:** openfootball's scores and Wikipedia's table differ for six clubs.

Campeonato Brasileiro Série A's 2003, 2006, 2007 and 2009 to 2017 seasons come from Wikipedia's results grids, without dates (4,732 matches). 2003 was the first season played as a double round-robin; earlier championships mixed groups and knockouts, and English Wikipedia's 2004, 2005 and 2008 articles have no grid, so those seasons aren't included. 2018 to 2026 come from openfootball, in Brasília time. Ties are broken by wins, then goal difference and goals scored. The 2003 rulings that moved points between clubs over ineligible players (Paysandu and Ponte Preta), and the deductions of Grêmio Prudente (2010), Flamengo and Portuguesa (2013) and Sport Recife (2018), are in `seeds/standings.yaml`. In 2016, Chapecoense v Atlético Mineiro, the last matchday after Chapecoense's air disaster, wasn't played: the grid marks it `C`, so it is `CANCELLED`, while the CBF counted it as a 3–0 defeat for both clubs. The final tables match Wikipedia's in 11 of 20 complete seasons:

- **Grid and table disagree:** 2003, 2006, 2007, 2009, 2012, 2014, 2015 and 2016, by a goal or two, or in 2003 and 2007 by a result, which also changes 2007's order between Flamengo, Santos, Cruzeiro and Fluminense. In 2016, Wikipedia's table also counts the double defeat.
- **Score:** in 2021, openfootball has Fortaleza 2–1 Bahia and Wikipedia's grid 1–1; verification reports it as a `MISMATCH`.
- **One goal:** in 2025, Wikipedia's table gives Bahia one more goal against and Fortaleza one more for than openfootball's scores, which match Wikipedia's grid.
- **2026:** openfootball's file stops at 277 results, with 102 matches still scheduled and one postponed, though the season ended on 2 December. It is `IN_PROGRESS` until openfootball catches up.

The Argentine Primera División's 2014, 2015, 2016-17 and 2017-18 seasons come from Wikipedia's results grids, without dates (1,468 matches). They were single round-robins, with a derby round in 2015 and 2016-17, so their grids leave the other direction of each pair blank, and those cells are no match (`wikipedia_partial_grid`). Earlier articles give only final tables, or an Apertura and a Clausura each (2008-09 and 2009-10), and 2016 was played in two zones, so they aren't included. 2018-19, 2019-20 and 2021 to 2024 come from openfootball; its 2020 file is the Copa Diego Maradona, played in groups and phases, and its 2025 file has only the first half-year's zones, so neither is included. Ties are broken by goal difference, then goals scored. Arsenal v Newell's Old Boys in 2015, which the AFA gave to Newell's because Arsenal fielded the ineligible Godoy, is `awarded`, and Newell's 2017-18 deduction is in `seeds/standings.yaml`. The final tables match Wikipedia's in 7 of 10 seasons:

- **2015:** Wikipedia's table keeps Arsenal's win on the pitch over Newell's, which the grid gives as awarded to Newell's.
- **2016-17:** the grid and the table differ by a goal for River Plate and Gimnasia de La Plata.
- **2017-18:** the grid puts San Martín de San Juan's home draws with Talleres (1–1) and Tigre (0–0) under the Temperley and Unión columns, so San Martín plays Temperley and Unión twice and Talleres and Tigre not at home, and four tables are a match off. They're stored as the grid gives them.
- **Score:** in 2018-19, openfootball has River Plate 2–3 Tigre and Wikipedia's grid 2–2; verification reports it as a `MISMATCH`.

La Liga's 1929 to 2011-12 seasons come from the results grids of English Wikipedia's season articles, each pinned to a revision. The grids give no dates, so these 22,396 matches have `kickoff_utc: null` and no `matchday`, and their tables can't be asked for `as_of` a date. 1936-37 to 1938-39 weren't played (Civil War). Relegation play-offs and the 1950-51 to 1955-56 relegation groups, which Segunda clubs played, aren't included. The 1986-87 second phase is: three groups of six (`GROUP`, named `Championship`, `Intermediate` and `Relegation`). Their tables count only second-phase matches, while the official 1986-87 ranking carried the first-phase points over. Clubs are served under their seeded names, so Atlético Aviación (1939–1947) is Atlético Madrid.

These seasons aren't verified, but a one-off cross-check against RSSSF found errors in Wikipedia's grids, which are served as Wikipedia has them until Wikipedia is corrected:

- **Wrong scores:** 28, in 1929-30, 1934-35, 1939-40, 1944-45, 1945-46, 1947-48, 1950-51, 1952-53, 1953-54, 1954-55, 1955-56, 1960-61, 1961-62, 1979-80, 1999-00, 2003-04 and 2006-07. In 1979-80 Málaga v Salamanca is `CANCELLED`, because the grid is empty, though the annulled 0–3 was reinstated in 1982.
- **Wrong team links:** in 1964-65, UD Las Palmas's results are attributed to CD Málaga. In 1988-89 and 1989-90, CD Málaga's results are attributed to Málaga CF, which was founded in 1994.

The full list, with the right values and their sources, is in [`wikipedia-corrections.md`](openspec/changes/archive/2026-11-18-la-liga-history-from-wikipedia/wikipedia-corrections.md).

Ligue 1 2019-20 was stopped after 279 matches; its 101 unplayed fixtures are listed as `CANCELLED`. So are the Eredivisie's 2019-20, abandoned after 232 matches with no champion, with 74 unplayed fixtures, and NAC Breda v SC Heerenveen in 2025-26, which openfootball marks cancelled.

Matches decided off the pitch (a forfeit or a disciplinary decision) have `awarded: true` and keep the score the source records. That's usually the awarded score (Union Berlin v Bochum 2024-25, `0-2`), but for SC Bastia v Olympique Lyonnais 2016-17 it's the 0–0 at abandonment: the LFP credited Lyon with the win and no goals. `played` says how much of the match took place: `FULL` (played to the end and overturned afterwards, as Union Berlin v Bochum was), `PARTIAL` (abandoned, as Bastia v Lyon was) or `NONE` (never kicked off, as Tottenham v Rennes in the Conference League 2021-22). Matches that weren't awarded are always `FULL`. For awarded matches the value is curated in `seeds/awarded.yaml`, with a source for each one. `played` is null for matches that aren't `COMPLETED`, and for an awarded match that hasn't been curated yet.

The seasons read from Wikipedia take their goal scorers from the match boxes' scorer lines: 644 seasons, with 50,105 goals. Each goal has its minute when the box gives one (`45+2'`, but none for a bare goal icon or a half such as `2T`), and whether it was a penalty or an own goal; an own goal is listed under the side it counted for, as the box lists it, and golden and silver goals count like any other. A scorer the box gives as `?` has no name. A box counts only when it lists as many goals for each side as its score, and a season keeps its scorers only when every match played lists them, since coverage is the season's; an awarded match lists none. So most domestic cup seasons have no scorers: their results tables don't give them. Neither do the Copa Libertadores' 1960s editions, the 1949 Copa América (a box lists one goal too few), three early Community Shields and two Cup Winners' Cup seasons (one box each without scorers). Four forfeits whose boxes don't say so were added to `seeds/awarded.yaml`: Partizani v Benfica (1987-88 European Cup), Lazio v Barcelona (1975-76 UEFA Cup), Ajax v Austria Wien (1989-90) and PAOK v Paris Saint-Germain (1992-93).

Line-ups, substitutions and cards come from openfootball's `-full` files, for every World Cup and Club World Cup and for the 2025-26 seasons of the five leagues (about 3,000 matches). Request them with `expand=lineups,substitutions,cards` on `/v1/matches` and `/v1/matches/{id}`; every match also has `referee` and `attendance` (null where the source doesn't give them). Where they're incomplete:

- **Club World Cup 2018 and 2019:** starting line-ups only, with no substitutions or cards.
- **World Cups before 1970:** no substitutions, because none were allowed. Cards came in at the 1970 World Cup; for earlier tournaments the source records cautions and sendings-off as yellow and red cards.
- **Referees:** missing for the Club World Cup 2015 and 2016.
- **Attendance:** from 2018 on for the World Cup and Club World Cup.
- **Formation** (`4-3-3`) is worked out from how the source groups each line-up. It's not a verified tactical shape: Chelsea's 2025 Club World Cup final line-up reads as `5-3-2`. It's null when the source doesn't group the line-up.
- **Player links:** line-ups, substitutions, cards and goals link to players where squads are ingested: every World Cup, Club World Cup, Euro, Copa América and Africa Cup of Nations. Elsewhere they're names only. A name is compared with one side's squad (for an own goal, the other side's), in steps: the same name, the same surname, the same words in any order (`Mueller Thomas`), a given name alone (`Vinícius`), then a clearly closest spelling (`Bill` and `William Slater`, `Hadi Aghily` and `Hadi Aghili`). The first step that finds exactly one player decides, and a tie leaves the name unlinked. `seeds/players.yaml` maps the few spellings this can't decide (`Marc Degryse`, listed as `Marc De Grijse`), each with a source. A goal from a Wikipedia match box links first by the scorer's article: the squad entry with the same QID. Unlinked: 33 of 8,685 goals, 19 of 34,699 line-up entries, 6 substitutions and no cards.
- **Source errors kept as they are:** three line-ups list 10 starters (South Korea v Turkey, World Cup 1954; Palmeiras twice at the Club World Cup 2020), and the Club World Cup 2021 final splits `Hudson-Odoi` into two players.

A player is a person, not a squad line: Lionel Messi is one player with twelve squads across the World Cup, the Copa América and the Club World Cup. Each season with squads also reads its English Wikipedia squads article (`2018 FIFA World Cup squads`, `UEFA Euro 2024 squads`…), pinned to a revision. A row matches the squad entry with the same name, date of birth or shirt number, and gives it the name as Wikipedia writes it, a date of birth and the Wikidata QID of the linked article. The squad files still decide who was in a squad. Euro 1960 to 2016, the Copa América up to 2019 and every Africa Cup of Nations have no squad files, so their squads come from the squads article alone: one entry per row, in the squad of the team its section heading names, with the article's name, shirt number, position, date of birth and QID. A squad the article lists for a team that didn't play (Yugoslavia, expelled from Euro 1992; Argentina and Canada, which withdrew from the 2001 Copa América) is left out, and a heading with a country's old name (United Arab Republic, Congo-Léopoldville, Upper Volta) is mapped to its team in the seed. A QID that rows of two teams link is no player's: the 2000 Africa Cup of Nations article links four players of three teams to redirects back to itself, so those rows count as unlinked. After every sync, all squad entries are grouped into people. Entries with the same QID are one person and entries with different QIDs never are, so `Thomas Mueller`, `Mueller Thomas` and `Thomas Müller` are one player, and two Swedish Jan Olssons whom the squad files give the same date of birth are two. Entries without a QID are one person when their names match ignoring case, accents and punctuation, their birth years are equal, and either their dates of birth are equal or one is unknown and their nationalities are equal. The date of birth tells homonyms apart (two Brazilian Danilos born in 1991), and Euro and Copa América squads, which give only the birth year, join through the nationality. An entry with neither a QID nor a birth year, as early Copa América and Africa Cup of Nations rows often are, is the person of its team's other entries with its name within ten years, when those are one person or have no birth year either: Chile's Manuel Ramírez of 1922 and 1926 is one player. An entry that could join more than one person stays its own. `seeds/players.yaml` joins spellings the rule misses (Willi and Willibald Schmaus) and keeps apart entries it wrongly joins, each with a source. The grouping doesn't depend on which competitions were synced or in what order.

- **Name:** the Wikipedia spelling of the player's most recent squad (`Lothar Matthäus`, `Kim Tae-ho`, though the squad files write `Lothar Matthaeus` and `Kim Teaho`). Without one, the spelling with diacritics when a player's squads differ only in accents, otherwise the most recent squad's. `given_name` and `family_name` stay only when they spell the shown name.
- **Date of birth:** Wikipedia's when a squad has one, otherwise the squad files'. They disagree for about 500 entries, mostly in the World Cups up to 1962, where the files' dates look approximate (several are 1 January). Each squad keeps the file's date, and the Wikipedia name is in `squads` as `wikipedia_name`.
- **Wikidata:** `wikidata_id` is the QID of the player's Wikipedia article.
- **Nationality and position:** from the most recent squad. Every squad's own values, with the shirt number and the name as that file lists it, are in `squads`: `GET /v1/players/{id}?expand=squads`, or `squads` on a GraphQL `Player`. Nationality belongs to the squad: Puskás has a Hungarian squad (1954) and a Spanish one (1962). Club players without a country code in the squad file have the club's country.
- **Merged UUIDs:** when records are merged, the player keeps the UUID most of them had (the oldest on a tie). The others still answer `GET /v1/players/{id}` and GraphQL `player(id:)`, with the surviving `id`. Filters take only surviving UUIDs.

Coaches come from the head-coach line of each team in the same squads articles: one entry per coach and team-season, with the name as written, the role (`HEAD_COACH`, or `CARETAKER` for a caretaker or interim coach, or one who took over during the tournament, as three did at the 1998 World Cup) and the QID of the coach's article. A coach is the same person as the player they were when both link the same article, with one UUID: Didier Deschamps is a France player from 1998 and France's coach from 2014. A coach without a linked article is a person of their own. `GET /v1/coaches` (by `team_id` and `season_id`, or by `competition_id`) and `GET /v1/coaches/{id}` list each coach with their `coaching` entries. GraphQL has `coach`, `coaches`, `Season.coaches`, and `Player.coach` and `Coach.player` between the two roles. A coach who never played isn't a player, and the other way round. Coaches exist for the same seasons as squads.

The API reports all of this in a `coverage` field on seasons, matches, and player and coach listings (`scorers`, `players`, `coaches`, `lineups`, `substitutions`, `cards`), so "no scorers" is never mistaken for "no goals", and "no cards" in a season with `cards: full` means there were none.

### Verification

Seasons from openfootball are checked against English Wikipedia; seasons taken from Wikipedia aren't verified. Domestic league scores are checked against the results grid of the English Wikipedia season article, and cup and tournament scores (including penalty shootouts) against the match boxes of the season article and its group and knockout sub-articles, so a wrong score in either source shows up instead of passing silently. For these seasons Wikipedia is read only to compare: none of its values are stored or served.

Each verified match gets a `verification` object in the API (`null` elsewhere), and `/v1/matches?verification=MISMATCH` lists the disagreements:

| Status          | Meaning                                                   |
| --------------- | --------------------------------------------------------- |
| `VERIFIED`      | both sources have the same score                          |
| `MISMATCH`      | the scores differ; the stored score is kept as it is      |
| `UNCONFIRMED`   | openfootball has a result that Wikipedia doesn't have yet |
| `SOURCE_BEHIND` | Wikipedia has a result that openfootball doesn't have yet |

Statuses are recomputed whenever a `--verify` run checks a season again, and each disagreement is logged with both scores. An awarded match recorded with a level score isn't compared, since the source names no winner.

Line-ups, substitutions and cards are checked too, wherever Wikipedia has a line-up table after a match box: every World Cup match, the 2025 Club World Cup and the earlier Club World Cup finals. The league articles have none. Each such match gets an `events_verification` object, with the same statuses (`UNCONFIRMED`: the box has no line-up table; `SOURCE_BEHIND`: only Wikipedia has line-ups), and `/v1/matches?events_verification=MISMATCH` lists them. Players are paired by name (ignoring case, accents and punctuation, then by close spelling) or by shirt number. Starters, substitutes who came on and when each player went off or on are compared, and so are cards from 1970 on. Minutes agree within one. A table that records no cards, or no substitutions, isn't used for them. Each disagreement is logged with every difference, such as `Serbia: Aleksandar Luković: cards Y 73' vs Y 54', 2Y 74'`.

A season is checked again only when something it depends on changed: its data was re-synced, one of the Wikipedia pages it was compared with has a new revision, or its last check is more than a week old (at most a seventh of the seasons per run, oldest first). The weekly check catches what a revision can't show, such as an edit to a template the article includes. A season that isn't checked again keeps its statuses, and the log repeats them, marked `unchanged`, with each disagreement's stored score. `verification.checked_at` is the time of the last actual comparison. The revision IDs of the pages read are kept to decide this; they're never served.

### Standings

`/v1/seasons/{id}/standings` returns a league season's table, or one table per group for a tournament's group stage (the UEFA league phases are one table). The tables are computed from the stored results:

- **Rows:** played, won, drawn, lost, goals, goal difference and points per team.
- **Ranking:** the competition's own rules for that era. That means two points for a win before the 1990s in tournaments, goal average in the 1960s, head-to-head first in La Liga, Serie A and UEFA groups, and points per game for Ligue 1 2019-20.
- **Options:** `as_of=YYYY-MM-DD` gives the table on any date, and `expand=teams` embeds the teams. A season with matches without a date counts them in its tables, but answers `as_of` with 422 (`season_without_dates`), since those matches can't be placed before or after a date.

```sh
curl "localhost:8000/v1/seasons/{id}/standings?as_of=2023-12-31&expand=teams"
```

The rules for each competition are declared in `seeds/competitions.yaml` (`standings`), with the regulation each era follows.

openfootball records results, not sanctions. Point deductions, and orders decided off the table (a relegation play-off, lots), are curated in `seeds/standings.yaml`, each with its reason and source. Rows list the adjustments applied, and `tied: true` marks teams that results alone don't separate.

Final tables are also checked against the standings tables of the Wikipedia season article and its group sub-articles. Each row of a final table gets a `verification` status: `VERIFIED` when position, played, won, drawn, lost, goals and points all agree, `MISMATCH` when any differs (logged with both), and `UNCONFIRMED` when no Wikipedia table holds the same teams. This is how a missing deduction or a wrongly encoded tie-breaker shows up.

Groups that openfootball lists by matchday only, such as the 2023-24 Champions League, are found from who played whom, and come without a group name.

Known gaps:

- **Not included:** FIFA Intercontinental Cup 2024 (no openfootball data), Africa Cup of Nations qualifying, Copa Libertadores 1967, 1969 to 1994 and 1997 to 2006 (Wikipedia gives their group stages as standings only, and their knockouts without dates), Copa Sudamericana 2002 to 2011 (no source with every match) and 2026 (no openfootball file yet). Campeonato Brasileiro Série A before 2003 and in 2004, 2005 and 2008 (no results grid on English Wikipedia). The Argentine Primera División before 2014 and in 2016 (no results grid of one championship on English Wikipedia), and 2020 and 2025 (openfootball's files aren't a league season).
- **Other super cups and league cups:** only the UEFA Super Cup, the Intercontinental Cup and the super cups of England, Spain, Germany, Italy and France are included. There's no league cup besides the EFL Cup.
- **DFB-Pokal 2025-26:** openfootball's file stops after round 2, so the season isn't included yet.
- **Unlinked names:** a name that fits two squad members stays unlinked, as `Silva` does at Euro 2024 (António or Bernardo), and so does `N.N.` (Palmeiras, Club World Cup 2020). When a squad lists one name for two players, each entry's `listed_name` adds its shirt number: North Korea's 2010 squad has `Pak Nam Chol (4)` and `Pak Nam Chol (14)`.
- **Squad file rows:** players listed without a birth date (Alberto Denegri, Peru 1930) have no birth year unless Wikipedia gives one, and the few listed with position `?` have no position. Managers listed in the squad files aren't squad entries; coaches come from Wikipedia.
- **Early Copa América squads:** up to the 1960s many rows have no shirt number, no date of birth or no linked article: 741 of the 7,372 Copa América entries up to 2019 have no date of birth and 1,028 no QID. An entry with neither joins its team's entries of the same name within ten years, which removes 256 duplicate people here and in the Africa Cup of Nations; the rest, with a name no nearby squad repeats, are people of their own. Coach lines that name nobody (`n/i`) or a committee give no coach.
- **Early Africa Cup of Nations squads:** as with the early Copa América, many rows up to the 1990s have no shirt number, date of birth or linked article: of 9,530 entries, 1,054 have no date of birth and 1,272 no QID.
- **Squad rows without a match:** about 1% of squad entries match no row of their Wikipedia article, mostly in the World Cups up to 1950 and at the Club World Cup. They keep the squad file's spelling and date, and join others only by name. Wikipedia links two Hienghène Sport players of 2019 to one article: the two stay apart, and the QID goes to one of them.
- **Spellings that don't fold equal** (`Willi` and `Willibald Schmaus`, transliterations) are two players unless their Wikipedia rows link the same article or `seeds/players.yaml` joins them.
- **Standings tie-breakers needing cards or coefficients** (fair play, UEFA coefficient) aren't computed. Teams they would separate are marked `tied`, unless `seeds/standings.yaml` gives their order.

## How it works

- `seeds/competitions.yaml`: the competitions, their source files, and each file's hand-verified time zone. A season taken from Wikipedia lists its pages instead, each pinned to a revision (`wikipedia_source`). `just wikipedia-pins "<article>"` prints the pins at the current revisions, and given the competition QID and season label it lists what moving them would change. Pinned revisions are fetched once and cached under `.cache/sources/wikipedia`. A season can read a heading as the round it stands for (`rounds`), such as the 1950 World Cup's `Final Round`, which was a round robin. A season's squads can name their Wikipedia squads article (`squads.wikipedia`, pinned the same way): `just wikipedia-pins "<article>" --squads` prints the pin, and given the competition QID and season label it lists the rows and coaches that moving it would change.
- `seeds/wikipedia_qids.yaml`: the Wikidata QID of every article title a pinned revision links (clubs and squad players), frozen when it was pinned, so an article moved or turned into a disambiguation page later can't change what a pinned season means. `null` is an article without an item. The sync never looks these titles up: a pinned revision linking a title the file lacks fails its season until `just wikipedia-qids` adds the missing titles with their current QIDs. It never changes an entry already there; a wrong one is fixed by hand. A changed entry re-syncs only the seasons that link its title.
- `seeds/players.yaml`: corrections to how squad and coaching entries are grouped into people (`same` and `distinct`, which also overrule QIDs) and to how goal and event names resolve (`names`), each with a source. An entry is named by competition and team QIDs, season label and listed name, with `role: coach` for a coaching entry. One naming an entry missing from a synced season fails the sync.
- `seeds/standings.yaml`: point deductions and off-the-table orders for standings, each with a source.
- `seeds/teams.yaml`: canonical teams, each with its Wikidata QID and every openfootball spelling. A team that appears only in Wikipedia seasons has no spelling: the QID of the club article a match box links identifies it. A season whose file uses a team name not listed here fails to sync. A spelling can apply only from or until a year (`{name: "Yugoslavia", until: 1992}`), for a name that meant different teams over time. `reference_wikidata` lists other Wikidata items verification references use for the same side (the Dutch East Indies of 1938, linked as Indonesia). `tools/propose_teams.py` drafts entries for new sources; review them before committing.
- `just sync` is idempotent: running it again with unchanged sources leaves the database byte-for-byte identical, UUIDs included.
- Design and specs: `openspec/changes/init-football-api-v0.1/`.

### Sync command

`just sync` runs `python -m football_api.sync` over every competition. It can also be scoped and run unattended, e.g. from a scheduler:

```sh
python -m football_api.sync --competition Q324867 --verify   # La Liga only, then verify it
just sync-competition Q324867 --verify                       # the same, after local migrations
```

- `--competition QID`: only this competition (its Wikidata QID, as in `seeds/competitions.yaml`). Repeatable. Default: all of them.
- `--verify`: after syncing, check the scores of the seasons that name a reference and are due (see [Verification](#verification)).
- `--full`: re-sync and re-verify every season, even those whose inputs haven't changed.
- `--no-refresh`: use the existing source checkouts without fetching.

Each season is synced in its own transaction, so a broken file costs only that season, and the log has one line per season. A season is skipped, and logged as `unchanged`, when nothing it reads has changed since its last successful sync: its source files, its entry in `seeds/competitions.yaml` (including its Wikipedia pins), `seeds/teams.yaml`, and the code. Any code change makes the next run a full one. The sync never runs migrations: the API container applies them on start.

| Exit code | Meaning                                                                                            |
| --------- | -------------------------------------------------------------------------------------------------- |
| 0         | every requested season synced; verification findings never fail a run                              |
| 1         | a season, the seed step or the person identity step failed (the other seasons are still committed) |
| 2         | usage error, e.g. an unknown QID; nothing was written                                              |
| 3         | the database schema isn't at the code's migration head; nothing was written                        |
| 4         | another sync is running against the same database; nothing was written                             |

## Development

```sh
just install     # uv sync
just up          # start postgres (+ api)
just test        # pytest in parallel; db tests create throwaway databases on that postgres
just typecheck   # pyright, strict
just psql        # database shell
```

## Data sources and licenses

| Source                                              | License                                                         | Seasons                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                            |
| --------------------------------------------------- | --------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [openfootball](https://github.com/openfootball)     | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)   | every season, except those below                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                   |
| [English Wikipedia](https://en.wikipedia.org/)      | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) | UEFA Champions League (European Cup) 1955-56 to 2010-11; UEFA Europa League (UEFA Cup) 1971-72 to 2019-20; UEFA Cup Winners' Cup 1960-61 to 1998-99; FA Cup 1871-72 to 2017-18; EFL Cup 1960-61 to 2017-18; Copa del Rey 1903 to 2019-20; DFB-Pokal 1952-53 to 2017-18; Coppa Italia 1922 to 2019-20; Coupe de France 1917-18 to 2023-24; KNVB Cup 1898-99 to 2023-24; Taça de Portugal 1938-39 to 2023-24; La Liga 1929 to 2011-12; Football League First Division 1893-94 to 1991-92; Bundesliga 1963-64 to 2009-10; Serie A 1929-30 to 2012-13; Ligue 1 1932-33 to 2013-14; Eredivisie 1956-57 to 2017-18; Primeira Liga 1934-35 to 2017-18; UEFA European Championship 1984 and 1992; CONMEBOL Copa América 1916 to 2019; CONMEBOL Copa Libertadores 1960 to 1966, 1968, 1995, 1996 and 2007 to 2011; CONMEBOL Copa Sudamericana 2025; CAF Africa Cup of Nations 1957 to 2025; UEFA Super Cup 1973 to 2025; Intercontinental Cup 1960 to 2004; FA Community Shield 1908 to 2025; Supercopa de España 1982 to 2026; DFL-Supercup 1987 to 2025; Supercoppa Italiana 1988 to 2025-26; Trophée des Champions 1995 to 2025; goal scorers from those seasons' match boxes; player names, dates of birth and Wikidata QIDs, and coaches, for the squads of the FIFA World Cup 1930 to 2026, FIFA Club World Cup 2000 to 2025, UEFA European Championship 1960 to 2024, CONMEBOL Copa América 1916 to 2024, and CAF Africa Cup of Nations 1957 to 2025 |
| [Wikidata](https://www.wikidata.org/) (identifiers) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/)   | team and competition identity                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                      |

Every season has a `source` with its publisher, its license as an SPDX identifier (`CC0-1.0` or `CC-BY-SA-4.0`) and the pages it was read from, and every match has the `license` of its season. A Wikipedia season links the exact revision of each article it was taken from (`https://en.wikipedia.org/w/index.php?oldid=…`), where the article's history credits its authors. The match data was extracted from the articles' match boxes, or for La Liga their results grids, and reshaped into this API's records.

Data from a Wikipedia season, and anything derived from it, is served under CC BY-SA 4.0: its matches, and the standings and team listings computed from them. So are the names, dates of birth and QIDs players get from the squads articles, and the coaches. If you reuse it, credit English Wikipedia and its contributors, link the license, and share what you build from it under the same license. Data from openfootball seasons is CC0, with no conditions; to use only that, filter on `license`.

Rankings, point deductions and other curated decisions in `seeds/` cite their sources, which are only referenced, never copied.

## License

The code is released under the [MIT License](LICENSE). For the data it serves, see [Data sources and licenses](#data-sources-and-licenses).
