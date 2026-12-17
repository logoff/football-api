# Proposal

## Why

Every Wikipedia season in the catalog comes from English Wikipedia. For some leagues the local-language Wikipedia has much more: Spanish Wikipedia lists every match of many Argentine championships, with dates and kickoff times, where the English articles give only the final table, and Portuguese Wikipedia has the Série A results grids English Wikipedia lacks. Club identity doesn't depend on the language: every wiki links its clubs to articles that share one Wikidata item.

A spike on 2026-12-17 read the season articles of both leagues on their local wiki, with a parser for match lists (tables whose header names a `Local` and a `Visitante` column) and for grids:

| Wiki | Articles | Complete league championships the catalog lacks                                                                                        | Also                                                                             |
| ---- | -------: | -------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| es   |      154 | 1931 (306 matches), Metropolitano 1973, 1975, 1977, 1978 and 1980–1984 (272 to 506 each); 1932 and 1961 within six matches of complete | dated matches, most with kickoff times, for 2014 to 2024                         |
| pt   |       58 | Série A 2005 (22 clubs, 462 matches) and 2008 (380)                                                                                    | a second grid for 2006 to 2017; only scattered phases before 2003, none for 2004 |

The Spanish lists name clubs as plain text (`Gimnasia (LP)`), not as links. On the same page, though, the final table or the infobox links almost every name, so a name resolves through a link with the same text, and the spike found five names in 44 articles that resolve no other way. The Spanish articles for 1991-92 to 2013-14 give only tables, as the English ones do.

## What Changes

- **A pin can name its wiki.** `wikipedia_source` pins take `wiki: es` or `wiki: pt` (default `en`). The source links that wiki's revision, the revision cache keeps each wiki apart, and `seeds/wikipedia_qids.yaml` freezes the QIDs of the titles each wiki links, keyed `[es] Title` outside English.
- **Match lists as a source.** A league season seeded with `wikipedia_layout: lists` reads every table whose header names a home and an away column (`Local`/`Visitante`, `Mandante`/`Visitante`), with merged cells expanded. The caption above the rows is the round: `Fecha 7` is matchday 7 of the league, and a caption the season doesn't want (a play-off) is left out with `wikipedia_skip`. A date column gives each match's date, the year inferred from the season, and a time column its kickoff, in the season's `tz`.
- **Club names without links.** In a list or a grid, a club shown without a link resolves through a link with the same text on the same revision, or through the season seed's `wikipedia_row_qids`, which already names grid rows by what they show. Where the page links a name to several items (`Banfield` to the town and the club), the one that is a club in `teams.yaml` wins. A name that resolves no other way fails the season. Results grids whose rows show plain names and whose columns abbreviations are read the same way, when the season says `wikipedia_layout: unlinked_grids`.
- **Argentine Primera División from Spanish Wikipedia:** 1961 and the Metropolitano championships of 1973, 1975, 1977, 1978 and 1981 to 1984, each a season of its own (`1975 Metropolitano`). 2014, 2016-17 and 2017-18 move from the English grids to the Spanish lists, which add dates and kickoff times; the scores were compared first (D6). 1931, 1932 and 1980 are left out: their lists disagree with both Wikipedias' tables. 2015 stays on the English grid, whose Arsenal v Newell's is the awarded result. Season labels grow from 16 to 32 characters.
- **Série A 2005 and 2008 from Portuguese Wikipedia's grids.**
- **Not in this change:** the Nacional championships (group stages and knockouts), 1991-92 to 2013-14 (no lists on either wiki), Brazil before 2003. Other leagues and cups follow in their own changes, the largest gain first: Serie A's dated match lists on Italian Wikipedia, then the German, French and Dutch articles, then the cups. Checking English-Wikipedia seasons against the local wiki is a later change too.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: pins on other wikis, match lists, club names without links.
- `season-sources`: a season's pages can be on any Wikipedia.
- `catalog`: more Argentine and Brazilian seasons.

## Impact

- **Code:** the pin model, the revision store and its cache, the title-QID map and its tool, the Wikipedia client (one per wiki), a match-list reader, and name resolution in both readers.
- **Seeds:** `competitions.yaml` pins on `es` and `pt`, `wikipedia_qids.yaml` entries keyed by wiki, and the clubs the new seasons add.
- **Data:** about 3,800 Argentine matches with dates and 842 Brazilian matches without; 1,468 Argentine matches gain dates.
- **Docs:** README coverage, sources and attribution (Spanish and Portuguese Wikipedia, CC BY-SA 4.0).
- **PRs:** this proposal, then the wiki on pins, then match lists and names, then Argentina, then Brazil, then the archive.
