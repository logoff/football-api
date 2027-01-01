## ADDED Requirements

### Requirement: Score corrections from a second Wikipedia

A league season read from Wikipedia MAY list `wikipedia_corrections`: a second Wikipedia page, pinned, the third source that sides with it, and matches by home and away QID with the score the season's pages give (`was`) and the page's (`score`). The sync SHALL store the page's score for each, before the season is dated, and credit the page among the season's pages.

#### Scenario: A corrected score

- **GIVEN** a grid giving Alpha v Beta as 2–1, and a correction with `was: 2–1` and `score: 1–2`
- **WHEN** the season is read
- **THEN** Alpha v Beta is 1–2, and the correction's page is among the season's pins

### Requirement: A correction that no longer fits

A correction whose clubs give no match, or more than one, or whose match isn't scored `was` on the season's pages, SHALL fail the season.

#### Scenario: The page has changed

- **GIVEN** a correction with `was: 3–1` for a match the grid gives as 2–1
- **WHEN** the season is read
- **THEN** it fails, naming the match and both scores
