# Design

## Context

Four leagues come from one Wikipedia alone and have never been compared with a second: the Football League First Division (88 seasons, English), Serie A (81, Italian), Ligue 1 (76, English) and the Bundesliga (47, Italian). Their final tables are checked against the source's own, which catches a grid that contradicts its own article, but not a page wrong in both. Pairing La Liga with Russian Wikipedia (la-liga-dates-from-russian-wikipedia) found 28 differing scores and a club linked to the wrong item.

## Goals / Non-Goals

**Goals:** a repeatable report of every score a second Wikipedia gives otherwise, for those four leagues.

**Non-Goals:** changing stored data. Which side is right needs a third source; the report says where to look.

## Decisions

### D1. Pins in their own seed, read by a command

`seeds/cross_checks.yaml` lists, per competition, a second Wikipedia and its page for each season, pinned to a revision. `just cross-check [QID…]` reads each season as the sync does and the other page, and prints every differing score. The sync never reads that seed, so a page that won't read there fails nothing, and the seasons' fingerprints don't change.

### D2. The other page's grid, paired by club

The other Wikipedia's headings name no rounds the grid reader knows, so the command takes the page's one results grid with as many clubs as the season: linked rows and columns (`grids`), or columns numbered 1 to N in row order (`numbered_grids`, as in Russian Wikipedia, tooltips unread). Row clubs resolve through the title seed and a season's `qids`. Matches pair by home and away club; a fixture given more than once on either side isn't compared, and fixtures only one side gives are counted apart.

### D3. Titles in the title seed

`just wikipedia-qids` also records the clubs the cross-check grids link, so the command reads them as the sync reads its own pins.

### D4. One club left over on each side is the same club

Other Wikipedias often link today's club for an older one (Sampdoria for Sampierdarenese, Toulouse FC for the 1937 club) or a title without an item. When exactly one club of the other grid isn't the season's and exactly one of the season's isn't the grid's, they are taken as the same club and the report notes it. With more than one each, they stay apart and their fixtures are counted as given by one side only.

### D5. Two clubs swapped on the page

A page can give two clubs' columns, or their names on both row and column, in each other's place: Russian Wikipedia's Ligue 1 1955-56 has Nancy's results under Sochaux and back. When a season shows more than five differences, every swap of two clubs is tried, as columns and as names; one that halves the differences is taken and noted, and the rest are reported.

### D6. The report as a document

`--report` writes the differences and notes as Markdown, kept in `docs/cross-check.md` and linked from the README, so the differences can be settled one by one.

## Risks / Trade-offs

- **A swap found by chance:** in a season with many real differences a swap could halve them by accident. Accepted: the note names it, and the clubs' scores can be read on the page.
