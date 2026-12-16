# Tasks

## 1. Code

- [x] 1.1 The reader reads each box's scorer cells into goals (D1) and merges them across copies, with unit tests for minutes, penalties, own goals, unknown scorers, golden goals, cards and counts.
- [x] 1.2 The goals reach parsed matches; the sync keeps a season's only when every played match lists them (D2), after awarded flags, with DB tests.
- [x] 1.3 Squad seasons look up the scorer articles' QIDs and link goals by QID first (D3). The titles go in `seeds/wikipedia_qids.yaml`. `just test` and pyright pass.

## 2. Data

- [x] 2.1 Four forfeits in `seeds/awarded.yaml` with sources (D4).
- [x] 2.2 README (coverage table, how box scorers are read, player links, sources) and `openspec/config.yaml`. Local sync: Copa América 2,520 of 2,529 goals linked, AFCON 1,985 of 2,007, Euro 414 of 415.

## Workflow follow-up

- Archive the change after the code and data PRs.
