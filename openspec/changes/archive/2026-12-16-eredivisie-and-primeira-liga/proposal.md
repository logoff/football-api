# Proposal

## Why

The catalog has the five big leagues back to their first seasons, but none of the next tier of European leagues. The Eredivisie and the Primeira Liga are the ones most present in the European cups we already hold: Ajax, Feyenoord, PSV, Benfica, Porto and Sporting play there, but their league seasons aren't in the API. The same Wikipedia results grids that gave the big leagues their history (`historic-top-flights-from-wikipedia`) cover both leagues from their first season, and openfootball's `europe` repository has the recent seasons with dates.

A spike on 2026-12-16 read every candidate season article at its current revision with the existing grid reader:

| League                         | Seasons | Results grid                                                | Matches | New clubs |
| ------------------------------ | ------: | ----------------------------------------------------------- | ------: | --------: |
| Eredivisie, 1956-57–2017-18    |      62 | 62; 2007-08's grid sits under `Match table`                 |  18,708 |        27 |
| Primeira Liga, 1934-35–2017-18 |      84 | 84; 2015-16 to 2017-18 sit under `Season summary / Results` |  18,530 |        47 |

openfootball/europe has both leagues from 2018-19 to 2026-27, with dates: `netherlands/<season>_nl1.txt` and `portugal/<season>_pt1.txt`.

The spike also found two ways a grid can silently merge two clubs into one, which the reader accepts today:

- **A row that links a redirect to another club.** In 1958-59, `Scheveningen Holland Sport` redirects to `ADO Den Haag`, which also plays that season. Both rows resolve to ADO's QID: the season has 306 matches but only 17 clubs, and ADO plays "itself".
- **Two rows that link the same article.** From 1959-60 to 1967-68, Fortuna '54 and Sittardia both link `Fortuna Sittard`, the club their 1968 merger formed. A title-to-QID override can't tell them apart, since both have the same title.

## What Changes

- **New competition: Eredivisie** (Q167541), `CLUB`, `DOMESTIC`, `LEAGUE`, `NL`, with 71 seasons:
  - 1956-57 to 2017-18 from the Wikipedia grids, without dates
  - 2018-19 to 2026-27 from openfootball. 2019-20 was abandoned with 232 of its 306 matches played, and is stored as the source gives it, as Ligue 1 2019-20 is.
- **New competition: Primeira Liga** (Q182994), `CLUB`, `DOMESTIC`, `LEAGUE`, `PT`, with 93 seasons:
  - 1934-35 to 2017-18 from the Wikipedia grids, without dates. That includes the four `Campeonato da Liga` seasons before 1938-39, which Wikipedia and the league count as Primeira Liga seasons.
  - 2018-19 to 2026-27 from openfootball
- The championships played before each league existed are left out: the Dutch regional championship and its play-off (1898–1956), and the Campeonato de Portugal, a cup.
- **A grid season fails when two rows resolve to the same club.** It names the page, the revision and both rows. A season seed fixes it with `wikipedia_qids` for a redirect such as `Scheveningen Holland Sport`.
- **A season can give a grid row's QID by the name the row shows.** A new `wikipedia_row_qids` map takes a row's displayed name (`Fortuna '54`, `Sittardia`) to a QID, for rows that link the same article. It applies to the row and to the column at the same position.
- **Standings eras** for each league: two points for a win until 1994-95, then three. Each league PR settles its tiebreakers, title play-offs and deductions in `seeds/standings.yaml`, from a table check against Wikipedia's league tables. Each league PR reports how many tables match.
- **Teams:** about 74 new clubs in `seeds/teams.yaml`, by Wikidata QID, including Fortuna '54 (Q14919844) and RKSV Sittardia (Q2257778). The openfootball spellings of the 2018-19 onwards seasons are added to the clubs they name.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `catalog`: two new competitions and their seasons.
- `ingestion`: a grid season fails when two rows resolve to the same club, and a seed can give a row's QID by its displayed name.

## Impact

- **Seeds:** `competitions.yaml` gets two competitions and 164 seasons, `teams.yaml` about 74 clubs and the openfootball spellings, `standings.yaml` play-offs and deductions, `wikipedia_qids.yaml` the titles the new pins link.
- **Code:** the grid reader keeps each row's displayed name, checks that no two rows share a club, and reads `wikipedia_row_qids`.
- **Sources:** the `europe` openfootball repository, which Ligue 1 already reads.
- **Data:** about 37,200 matches without dates, and about 2,800 with dates.
- **Docs:** README coverage table and known gaps.
- **PRs:** this proposal, then the code, then the Eredivisie, then the Primeira Liga, then the archive.
