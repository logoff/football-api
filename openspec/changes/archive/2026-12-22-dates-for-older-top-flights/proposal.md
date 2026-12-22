# Proposal

## Why

Many older top-flight seasons have no match dates, because they come from English Wikipedia's results grids: La Liga 81 seasons, Ligue 1 75, the Primeira Liga 84 and Campeonato Brasileiro Série A 14. Serie A, the Bundesliga and the Eredivisie got their dates from Italian and Dutch Wikipedia, so a spike on 2026-12-22 looked for the same in these leagues. It read each undated season's article on its home Wikipedia (Spanish, French, Portuguese) and on Italian Wikipedia, ran the readers the project has, and compared every match it read with the stored scores, settling differences with both Wikipedias' final tables.

- **Home wikis rarely give dates:** Spanish Wikipedia gives La Liga 1929, 1929-30 and 2011-12 as dated match lists; French Wikipedia no Ligue 1 season; Portuguese Wikipedia no Primeira Liga season, and Série A only as attendance tables.
- **Italian Wikipedia** has paired matchday tables for La Liga 1929 to 1931-32, 1970-71 and 2009-10 to 2011-12, Ligue 1 1977-78, 2012-13 and 2013-14, and Primeira Liga 2017-18.
- **Scores:** the Spanish lists agree with every stored score but Racing de Santander v Europa 1929-30, where they give 6–0 and our grid 6–1; both final tables and RSSSF say 6–0. Italian Wikipedia's tables have 2 to 12 scores the final tables contradict in La Liga 1929, 1931-32, 1970-71 and 2009-10 and Ligue 1 1977-78.
- **Dates:** Italian Wikipedia's Ligue 1 2012-13 and 2013-14 and La Liga 2010-11 and 2011-12 tables give one date per matchday, the Saturday, for matches played over three or four days. Spanish Wikipedia's 2011-12 list keeps the first matchday on 21–23 August 2011, though the players' strike moved it to January, as the article itself says.

## What Changes

- **La Liga 1929 and 1929-30** come from Spanish Wikipedia's match lists, with dates and matchdays, and three kickoff times. Racing v Europa 1929-30 becomes 6–0.
- **Primeira Liga 2017-18** comes from Italian Wikipedia's paired matchday tables, with dates and matchdays. They agree with the English grid in every score.
- **Match lists** read a score written `2:3`, where the list has a time column of its own, and a `—` in the time column as no kickoff.
- **No change** for Ligue 1 and Série A: no Wikipedia gives their undated seasons with a date for each match.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: colon scores and missing kickoffs in match lists.
- `catalog`: where La Liga's and the Primeira Liga's older seasons come from.

## Impact

- **Code:** two patterns in the match-list reader.
- **Seeds:** three seasons re-pinned: two on `es`, one on `it`.
- **Data:** 486 matches gain their date and matchday; one score corrected. No clubs or match counts change.
- **Docs:** README La Liga and Primeira Liga paragraphs, sources table, known La Liga errors (27, from 28).
- **PRs:** this proposal, La Liga, Primeira Liga, the archive.
