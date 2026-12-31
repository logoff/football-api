# Design

## Context

A Wikipedia season resolves each club through the QID the title seed gives its article, to the team seeded with that QID (`Teams resolved by Wikidata QID`). A season's `wikipedia_qids` maps a title the seed has no item for, one season at a time. `TeamSeed` must have a QID or an openfootball spelling, and the sync keys a team by its `wikidata` and `openfootball` external refs.

The box season (`wikipedia_layout: boxes`, `coppa-italia-from-italian-wikipedia`) reads the Italian `{{Incontro di club}}`, labels rounds from headings, and checks ties by date.

## Goals / Non-Goals

**Goals:** every Copa del Rey edition whose Spanish article boxes its matches read from it; clubs without an item kept as teams instead of dropping their rounds.

**Non-Goals:** editions whose Spanish article boxes nothing (they stay on English Wikipedia: 1904–1906, 1937 and others); creating Wikidata items; scorers beyond what the boxes give; merging refounded clubs with their predecessors beyond what the sources link.

## Decisions

### D1. Spanish boxes

`parse_spanish_boxes` reads every `{{Partidos}}` from the page's `data-mw`, like the Italian reader: `local`/`visita` and the cell links for the clubs, `resultado` (with `prórroga` for extra time and `resultado penalti` for a shoot-out), `fecha` in its Spanish forms, `goleslocal`/`golesvisita` for scorers. Headings map to English rounds (`spanish_round_label`: `Dieciseisavos de final` → `Round of 32`, `Semifinales` → `Semi-finals`), and a box's own `competición` names its round where the headings don't. `ItalianBox` becomes `CupBox`, shared by both.

### D2. Teams named by a Wikipedia title

`TeamSeed` gains `wikipedia: list[str]`, title-map keys (`[es] Melilla Club de Fútbol`, an English title bare) that the title seed records with no item (`null`). A team needs an openfootball spelling, a QID or a key.

- **Resolution:** `seeded_qids` maps each key to the team's identity: its QID, else its first key. A box title with no item looks up its key there before it fails, so one entry covers every season that links it, unlike a season's `wikipedia_qids`. The verification's title lookup does the same.
- **Identity:** the sync stores each key as an external ref with source `wikipedia`. `find_team` matches on it with the others, so a team that later gets a QID keeps its row when the seed adds the QID next to the keys. `resolve_side` reads an identity shaped like a QID as `wikidata`, anything else as `wikipedia`.
- **Checks:** two entries with the same key fail the seed load. A key the title seed doesn't have, or has with an item, fails the sync before any season (`check_team_keys`): a club with an item is named by its QID.
- **A red link to a club with an item** goes on that club's entry (Melilla CF lists `[es] Melilla Club de Fútbol`). Each of the 87 titles is looked up on Wikidata by name and place before it gets an entry of its own.

Alternatives: a `wikipedia_qids` entry per season repeats the mapping in up to 13 seasons and can't name a club without an item. Minting a synthetic `Q`-like id would mix with real QIDs. Dropping the rounds (the rule today) loses most matches of 26 editions.

### D3. English pages in a box season

A box season's English pins, boxes and results-table rows alike, only give the rounds no local page has (`_round_of`, comparing rounds after `cup_label`), so the Spanish boxes win where both exist and an English final fills a page that leaves it out. Round names don't always line up (the Spanish `Ronda previa` is the English `First round` in 1962-63), so an English match with the same clubs on the same day as a local box is dropped too. `wikipedia_from` keeps its meaning for the English pages, the first round they give in full, and no longer cuts the local ones. A sub-article's suffix is taken after its own wiki's first pin.

### D4. The seasons

The editions are pinned on `es` at their current revisions, before their English pins, and an English final article without a round heading names it in `rounds` (`Match details: Final`). Spanish Wikipedia links today's club for some refounded ones, where the other sources link the club of the time: each season maps the title back in `wikipedia_qids` (Lleida, Badajoz, Compostela, Burgos before 1983, CD Condal, Figueres, Ensidesa), and the 1936 Burgos CF takes the red link `[es] Club de Futbol Burgos`. Clubs no synced match uses get no entry.

35 of the 43 editions move. 1969-70, 1971-72, 1978-79, 1987-88, 1992-93, 2003-04 (a tie whose winner is missing from the next round, or both of whose clubs play on), 1976-77 (a box without its result) and 1979-80 (a box linking Real Avilés for Ensidesa) stay on English Wikipedia. Where both Wikipedias give a dated match, 581 of 584 scores agree; the three that don't are listed in the README.

## Risks / Trade-offs

- [A red link names a club that has an item under another title, and gets an entry of its own] → each title is searched on Wikidata before it gets one; refounded clubs (Badajoz, Compostela) keep the item the other sources use only where the page means that club.
- [Teams without a QID can't be paired across sources] → they come only from Spanish boxes, where no other source has them.
- [A key's article gets an item later] → the frozen title seed keeps it `null` until `just wikipedia-qids` is run again; then the seed load fails and the QID goes on the same entry.

## Migration Plan

The sync creates the new teams; no schema change. Rollback is reverting the seed.
