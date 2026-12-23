## Context

`read_matches` reads a season's text file and, when the seed names a JSON mirror that `is_current`, uses the mirror instead. `is_current` compares matches, results, awarded markers and shoot-outs, but not goals: football.json has no scorers, so a mirror loses them.

## Decisions

### D1. Goals make a mirror stale

`is_current` is false when the text file lists more goals than the mirror. The whole season is then read from the text file, as it is for a mirror that's behind on results; the two never mix within a season.

*Alternative:* take results from the mirror and goals from the text. Rejected: the text file is the source the mirror is built from, and mixing two readings of one season risks a goal on a match the mirror reads differently.

### D2. A person that goes leaves the goals their name

A person of goals alone whose QID no goal keeps any more is deleted by the identity pass (link-box-scorers-by-qid D3). Goals still pointing at them, which a goal whose QID was cleared outside a sync can do, would block the delete. They keep the person's name as `scorer_name` and lose the link, as an unlinked goal does, so the pass never fails on them.

### D3. Capitals in the league files' names

The league text files write surnames in capitals (`Virgil VAN DIJK`), and some whole names (`MOHAMED SALAH`). A season read from an openfootball text file without squads stores its scorers' names as the World Cup files' are: capitals title-cased (`Virgil Van Dijk`, `Mohamed Salah`), the rest as written.

## Risks / Trade-offs

- [The text file's parse differs from the mirror's in some other way] → the text parser is the one used whenever a mirror is behind, which every new season already goes through.
