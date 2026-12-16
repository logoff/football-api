# Tasks

## 1. Code

- [x] 1.1 Squads style `wikipedia` and `sections` in the seed model, with validation: the pin and no files for that style, files for the others, `sections` only for it, and allowed on a season read from Wikipedia (D1). Seed tests.
- [x] 1.2 Read a `wikipedia` season's squads from its article: entries from rows, headings to teams through spellings, names and `sections`, coaches, external refs (D1, D2). DB tests: entries and coaches from the article, a re-sync with no requests, a heading of no team failing unless `sections` leaves it out, a heading mapped by `sections`.
- [x] 1.3 Coach lines naming nobody (D4), with a test. No stored coaching entry matches.
- [x] 1.4 `just test` and pyright pass.

## 2. Data

- [x] 2.1 Euro 1960–2016 pinned to their squads articles (`sections` for 1992 and 2000), the linked titles in `seeds/wikipedia_qids.yaml`, the Euro 1988 `names` overrides. Local sync: 15 seasons with squads, 3,393 entries, 161 coaches, and 339 of 342 Euro goals linked.
- [ ] 2.2 Copa América 1916–2019 pinned to their squads articles (`sections` for 2001), the linked titles. Local sync: 46 seasons with squads, 7,372 entries, 348 coaches, and every Copa América goal linked.
- [ ] 2.3 README (squads column, player links, how squads are read, a known gap, sources) and the `openspec/config.yaml` context. `just test` passes.

## Workflow follow-up

- Archive the change after the code and data PRs.
