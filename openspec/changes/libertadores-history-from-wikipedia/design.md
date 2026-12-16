# Design

## Context

See proposal.md. Tournament seasons from Wikipedia are read from the match boxes of their pinned pages: the edition article and the sub-articles `just wikipedia-pins` lists (source-older-seasons-from-wikipedia). Each box takes its stage from the headings above it, and a sub-article's suffix leads its headings (`first stage` → `First stage / …`). Clubs resolve through the QID of the article a box links, from `seeds/wikipedia_qids.yaml`. Boxes are merged across pages by date and linked titles, so a match two pages box with different titles stays twice.

## Goals / Non-Goals

**Goals:** every Copa Libertadores edition up to 2011 whose every match has a dated box, read as Wikipedia gives it.

**Non-Goals:** the 37 editions whose group stages are only standings tables. Reading them would mean seasons without group matches, or knockout ties without dates, which no other tournament in the catalog has. No reshaping of the early editions' formats either (D5).

## Decisions

### D1. Only the editions whose every match has a dated box

An edition is kept when its boxes, read once each, match the infobox's `Matches played`, counting a box without a score as an unplayed match. That rule gives 1960–1966, 1968, 1995, 1996 and 2007–2011. The rest are named in the README as a known gap, as Euro and Copa América editions without dates were before Wikipedia filled them.

*Alternative:* read the knockout tables of 1989–2006 too, as the domestic cups do. Those seasons would have knockouts but no group stage, which misleads more than a missing season does.

### D2. ISO dates in boxes

`_box_day` already reads `{{Start date}}`'s hidden ISO stamp, then `14 November 2023` and `November 14, 2023`. A bare `2007-01-30`, written without the template, is the last fallback. Only boxes and table rows the reader now leaves undated can change. A box season fails on one, so none is stored, but a results table season keeps a match without a date. D6 found 85 of them, in the FA Cup 1937-38 and five League Cup seasons, which now get their dates. They were checked against the finals' known dates.

### D3. Tie headings name no stage

CONMEBOL numbers its ties, and the 2009–2011 articles give each one a heading: `Match G1` in the first stage, `Match A`–`Match H` in the round of 16, `Match S1`–`S4` and `F1`–`F2` after. `round_label` drops a heading matching `Match` followed by one or two letters and up to two digits, as it drops `First leg`. So `Round of 16 / Match A` is `Round of 16`, and the first stage, renamed by the seed's `rounds` (`First Stage: Round 1`, as openfootball's 2012 file calls it), is `Round 1`.

*Alternative:* list every tie heading in `rounds`. It would take a dozen entries per season, and the label would still carry the tie.

### D4. One match per date, pair of clubs and goals

After the titles resolve, a box with the same date, the same two teams and the same goals for each team as an earlier box of the season is dropped, whatever the order of the sides. The goals matter: the FA Cup 2013-14 and the Copa del Rey 1924 each give a replay the first match's date with the sides swapped, and those stay two matches, as they are stored today. The merge by linked titles stays as it is, since it runs before the QIDs are known.

*Alternative:* pin only the pages each edition needs, leaving out the `… Finals` sub-articles. Every other tournament pins what `just wikipedia-pins` lists, and a later pin move would bring the duplicates back.

### D5. Stages as the articles give them

The early editions' rounds are read as headed: 1960's first round is `Preliminary round / Group 1` to `3` (two-club groups, so stage `GROUP`), and 1962, 1964 and 1965's semi-finals are `Semifinals / Group A` and `B` (stage `SF`). The seed renames only what wouldn't otherwise read, or would read in the wrong stage or phase: `First Stage` → `Round 1` (2007–2011), 1963's `Knockout stage` → `Semifinals` (its semi-final ties sit under that wrapper, so they would read as groups), 1968's `Second round` → `Second group stage` and 1966's `Semifinals` → `Second group stage`, whose two groups of three and four clubs were round robins, so they get tables in phase 2.

### D6. Checked against every stored Wikipedia season

Before the data PR, every season seeded with `wikipedia_source` (1,430) is read from its cached revisions with the old and the new reader, and the rows compared. The only differences allowed are matches gaining a date (D2).

### D7. Points

Two points for a win from 1960 and three from 1995, with goal difference then goals scored, the tiebreakers the catalog uses for the older tournaments. Ties on points were decided by play-offs in the early editions; those are matches in the data, and only the table's order depends on the tiebreakers.

## Risks / Trade-offs

- [A later revision splits an edition differently] → It's read only at its pinned revision, and `just wikipedia-pins` shows the diff before a pin moves.
- [A Wikipedia link to a wrong article, like the university for Universidad San Martín] → `reference_wikidata` maps it to the club; a QID no team has fails the season, so it can't be missed.
- [Dropping a box hides a real error] → Only a box with the same goals is dropped, so two pages that disagree on a score both stay, and D6 confirms no stored match is lost.
