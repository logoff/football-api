# Tasks

## 1. Pins on any wiki

- [x] 1.1 `WikipediaPin.wiki` (D1): cache path, source URL, one client per wiki. Verify with tests: an `es` pin caches apart from an `en` pin with the same revision, and its source links es.wikipedia.org.
- [x] 1.2 Title QIDs keyed by wiki (D2), and `just wikipedia-qids` looking each title up on its wiki. Verify with tests, and that the English entries load unchanged.

## 2. Match lists and names

- [x] 2.1 The match-list reader (D3), with merged cells, rounds, dates and kickoff times. Verify with tests on the 1931 and 2014 layouts.
- [x] 2.2 Name resolution (D4) for lists and unlinked grids, with `wikipedia_row_qids`. Verify with tests: a name linked elsewhere on the page, a seeded name, a known club among several items, and an unresolved one.

## 3. Argentina

- [x] 3.1 1961 and the Metropolitano championships from es, each checked as a round-robin, with the clubs they add, and season labels up to 32 characters. Verify with `just sync-competition Q223170`.
- [x] 3.2 Compare 2014 to 2017-18 between en and es (D6), then move them. List the differences in the PR.
- [x] 3.3 Table check, standings seeds, README.

## 4. Brazil

- [x] 4.1 Série A 2005 and 2008 from pt grids, with the clubs they add. Verify with `just sync-competition Q206813`.
- [x] 4.2 Table check, standings seeds, README.

## 5. Close

- [x] 5.1 `openspec/config.yaml` context. Verify with `openspec validate local-wikipedia-sources`.
