# Proposal

## Why

Most Coppa Italia seasons before 2020-21 come from English Wikipedia and hold only their late rounds, or only the final: 691 matches in the 36 seasons below, 72 of them dated, with 51 goals. Italian Wikipedia, the cup's own, boxes nearly every match of those seasons in `{{Incontro di club}}`, from the first round, with its date and scorers. Local Wikipedia should come first, and the scorers audit of 2026-12-30 found it the strongest source of historic cup scorers.

A spike and a local build on 2026-12-30 read all 75 Italian season pages:

- **Coverage:** 37 pages box every match of their season, 1922 to 2007-08 with gaps; the others box only the final (2008-09 to 2015-16) or a few matches. 1922 links 26 clubs that have no QID in the title seed, and Wikimedia stopped answering this machine before they could be looked up, so it stays on English Wikipedia for now.
- **Agreement:** 677 of the 691 matches English Wikipedia gives are in the Italian boxes with the same clubs and score. Of the other 14, three have the sides the other way round, seven have another score (1982-83, 1983-84, 1995-96 and four 1998-99 two-legged ties, where the English rows don't match either leg), and four name another club: Catania for Atletico Catania in 1997-98, and Cosenza Calcio 1914 for the Cosenza Italian Wikipedia links in 1998-99.
- **Identity:** the boxes link 170 club articles. 25 clubs, all from the lower divisions, are new to the seed. Four are clubs the seed has under another item: Italian Wikipedia's Ancona, Messina (two articles), Valdagno and Siracusa. One links a refounded club for the old one: Cesena FC (2018) for AC Cesena, as the English data has it.
- **Details:** 2,614 matches, all but one dated; 6,466 goals, 96% linked to a player. Two boxes give a year outside their season.

## What Changes

- **Italian cup boxes:** `wikipedia_layout: boxes` on a cup season reads Italian Wikipedia's `{{Incontro di club}}`: the date, the clubs from the box's top row (the template shows the name a club had that season), the score, extra time, a shoot-out, an award, and the scorers with penalties and own goals.
- **Italian round headings:** headings read as English rounds; a box under a heading that names none takes the round its own `Turno` names.
- **Clubs without a link:** a box that doesn't link a club has the name it shows as its side, whose QID `wikipedia_qids` must give.
- **Misdated boxes:** a new season option, `wikipedia_redated`, gives the date of a box whose page gets it wrong.
- **Ties checked by date:** after each knockout tie's last match, exactly one of its clubs plays again. This catches one club under two items.
- **Scorers match by match:** these seasons keep each box's scorers on its own, `partial` when some boxes list fewer than their score, instead of none at all.
- **36 Coppa Italia seasons from Italian Wikipedia:** 1935-36 to 1942-43, 1959-60 to 1966-67, 1968-69, 1969-70, 1976-77 to 1985-86, 1987-88 to 1989-90, 1995-96, 1997-98, 1998-99, 2006-07 and 2007-08.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: cup seasons from Italian match boxes, their rounds, ties and scorer coverage.
- `catalog`: where the Coppa Italia's older seasons come from.

## Impact

- **Code:** the `{{Incontro di club}}` parser and the Italian round labels; the cup reader's box branch and its tie check; `wikipedia_redated`; `boxes` allowed on cups; scorers kept match by match.
- **Seeds:** 36 seasons re-pinned on `it`, two corrected dates and one renamed heading; 25 clubs and 4 `reference_wikidata` in `teams.yaml`; about 2,200 Italian titles in the title seed.
- **Data:** about 1,900 more matches, 6,400 more goals, dates for 2,540 matches; 57 Coppa Italia seasons with scorers instead of 26.
- **Docs:** README coverage, sources and the Coppa Italia note.
- **PRs:** this proposal, the reader, the seasons, the archive.
