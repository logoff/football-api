# Tasks

## 1. Reader

- [ ] 1.1 Parse `{{Footballbox2}}` from `data-mw`: date, time, clubs, score, scorers, attendance, referee (D1, D2).
- [ ] 1.2 `wikipedia_layout: boxes`: matchdays, called-off and abandoned matches, `rounds` for a heading without a matchday, local kickoff times (D3).
- [ ] 1.3 Referee and attendance from the parsed match when no events file gives them; goals removed from a match that no longer lists them (D2).
- [ ] 1.4 Verify with `just test` and `just typecheck`.

## 2. Seasons

- [ ] 2.1 Re-pin the twelve seasons on Dutch Wikipedia, with `tz`, `wikipedia_qids`, the abandoned 2011-12 Excelsior v AZ and 1999-00's `rounds` (D4, D5); add the Dutch titles with `just wikipedia-qids`.
- [ ] 2.2 Verify with `just sync-competition Q167541` against the current seeds: only the expected scores, matches and details change.
- [ ] 2.3 README: coverage, sources and known errors.

## 3. Close

- [ ] 3.1 Verify with `openspec validate eredivisie-from-dutch-wikipedia`.
