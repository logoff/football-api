# Proposal

## Why

`coppa-italia-from-italian-wikipedia` moved the 36 Coppa Italia seasons whose Italian Wikipedia article boxed every match. Read again on 2026-12-30, at their current revisions, 14 more articles do: Italian editors have boxed them since the revisions the spike measured. Their seasons still come from English Wikipedia, which gives 152 matches in all, only the final in 10 of them.

- **Coverage:** 1958-59, 1970-71 to 1975-76, 1986-87, 1999-00 to 2001-02 and 2003-04 to 2005-06 box 64 to 150 matches each, 1,355 in all, every one dated, with 3,302 goals.
- **Agreement:** 151 of the 152 English matches are in the boxes with the same clubs and score. The other, 1999-00's Piacenza v Roma, is 0–1 in English Wikipedia and 0–3 after extra time in the Italian box, whose summary table agrees (Roma through 3–1 on aggregate).
- **What the reader doesn't take yet:** a year closing `Giornomese` (`17 agosto 2000`) or a link after `Anno`'s year (`1970 [[Central European Summer Time|CEST]]`); and a club readmitted after losing a tie, which the tie check fails: Alessandria, beaten by FEDIT in 1958-59's third round and readmitted to even out the fourth, as the page's note says.
- **Identity:** 10 lower-division clubs are new to the seed. Two links name another item than the other sources: today's Virtus Lanciano (2016) for Lanciano in 2005-06, as Cesena before, and AC Juve Stabia (1939-2001) in 1999-00, which the other sources hold as SS Juve Stabia.
- **1922** still can't move: its first round has Audace Livorno, which has no Wikidata item.

## What Changes

- **Dates:** a box's year may close `Giornomese`, and `Anno` may have text after its year; two years that differ fail the season.
- **Readmitted clubs:** a new season option, `wikipedia_readmitted`, lists by QID the clubs that lost a tie and still played on, with the page's reason; the tie check doesn't count them as playing again, and fails on an entry it doesn't need.
- **14 more Coppa Italia seasons from Italian Wikipedia**, with their round names, readmitted club and mapped clubs.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: the Italian box's year, and readmitted clubs in the tie check.
- `catalog`: the Coppa Italia seasons that come from Italian Wikipedia.

## Impact

- **Code:** the Italian date reader; `wikipedia_readmitted` and the tie check.
- **Seeds:** 14 seasons re-pinned on `it`; 10 clubs in `teams.yaml`; about 690 Italian titles in the title seed.
- **Data:** 1,203 more matches, all dated, and about 3,300 goals; the Coppa Italia's undated matches go from 358 to 251, and its seasons with scorers from 57 to 61.
- **Docs:** README coverage, sources and the Coppa Italia note; the API's scorer coverage description.
