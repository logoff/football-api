# Proposal

## Why

The Coupe de France comes from English Wikipedia, and most of its seasons give only the last rounds: 69 seasons with 1,989 matches, 60% of them undated, and none between 1918-19 and 1948-49 but 1917-18. French Wikipedia boxes the matches of many seasons in `{{Feuille de match}}`, dated and with scorers: every round from the first in 1917-18 to 1922-23, 1928-29 and 1929-30, and from the seventh round, about 200 matches a season, from 2018-19.

Two things stop those seasons from coming from it:

- **The reader:** the box season reads Italian `{{Incontro di club}}` and Spanish `{{Partidos}}` only.
- **Clubs without a link:** many boxes of the early rounds show an amateur club as plain text, with no article to name it, and some later rounds have one or two. A box season fails on a club it can't name unless `wikipedia_qids` gives its item.

## What Changes

- **French match boxes:** `{{Feuille de match}}` read like the Spanish boxes, with French round names, date forms, extra time, shoot-outs, forfeits and scorers.
- **Rounds with a club without a link:** in a French page, a round with a club the season can't name is left out, with every round before it, so the season keeps the complete rounds after it. A box the page gives no result for is left out.
- **21 Coupe de France seasons from French Wikipedia**, with their clubs: six English Wikipedia has no article for (1918-19 to 1921-22, 1928-29, 1929-30), 2020-21, which isn't stored, and fourteen whose French boxes add rounds, dates or scorers. 1922-23 (a quarter-final dated after its semi-final) and 2001-02 (boxes without dates) stay off it.
- **Clubs thrown out after winning:** a season may list a club that won a tie and was then excluded (`wikipedia_eliminated`), as `wikipedia_readmitted` lists one that lost and played on.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: French cup boxes; rounds left out for a club without a link.
- `catalog`: the Coupe de France seasons that come from French Wikipedia.

## Impact

- **Code:** the French box reader and its dispatch in the box season.
- **Seeds:** 21 Coupe de France seasons pinned on `fr`; 586 new clubs in `teams.yaml`, 259 of them named by a title only, and title keys on 17 existing clubs; about 1,900 French titles in the title seed.
- **Data:** the Coupe de France goes from 69 seasons with 1,989 matches to 76 with 2,937; the French seasons hold 1,303 matches, all dated but 26, with 3,185 goals.
- **Docs:** README coverage and sources.
