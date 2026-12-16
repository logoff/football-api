# Design

## Context

Cup seasons before openfootball are read by `read_season` with `wikipedia_tables: true` (domestic-cup-history-from-wikipedia). It reads match boxes and results tables, maps each heading path to a round label with `cup_label`, drops the rounds before `wikipedia_from`, and checks that each kept round's ties leave exactly one club each in the next round. A heading that names no stage fails the season. So does a club whose title has no Wikidata item, unless the season's `wikipedia_qids` gives one.

The spike (see proposal.md) found three kinds of blocker:

- **Headings** `cup_label` doesn't drop: `Main tournament`, `District 3` and `Southern District`, and `Central Zone` and `Série D`.
- **Clubs without an item.** Mostly regional amateur clubs, written in the tables without a link or with a link to no article. Recent Taça de Portugal first rounds have 15 to 30 of them.
- **Errors in the articles:** a club playing itself, and ties whose winner isn't in the next round.

## Goals / Non-Goals

**Goals:**

- Both cups from the first season English Wikipedia has an article for, as far as each bracket is complete, then openfootball's 2024-25.
- No new seed option: the existing ones cover everything else.

**Non-Goals:**

- Seasons without an English article. The Dutch and Portuguese Wikipedias have more, but they are other sources with other table shapes.
- Finding Wikidata items for the amateur clubs that have none. A round with such a club is left out, as in the earlier cups.
- The Taça da Liga, whose group stages the bracket check can't read, and the two countries' super cups.
- 2025-26, which openfootball doesn't have.

## Decisions

### D1. Two new competitions, one QID each

The KNVB Cup (Q216858) and the Taça de Portugal (Q29224) are each one competition with format `CUP`. Seasons up to 2023-24 come from `wikipedia_source` pins with `wikipedia_tables: true`. 2024-25 comes from openfootball/europe, with `tz: Europe/Amsterdam` and `Europe/Lisbon` and the season's Wikipedia article for verification.

### D2. Regional headings are part of their round

`cup_label` already drops headings that split a round by region (`Northern section`, `Zone A`). It now also drops:

- `<word> zone` and `<word> district`, such as `Azores Zone` and `Southern District`
- `district <n>`, `district north` and `série <letter>`, with `zone` and `section` as before

It also treats `main tournament` as a wrapper. The check that nothing else changed re-reads all 509 cup seasons already seeded, before and after: every match is the same.

- *Alternative:* a `rounds` entry per season. Rejected: nine seasons would each repeat the same headings, which are never a round of their own.

### D3. Each season from its earliest complete round

As in domestic-cup-history-from-wikipedia, the spike tried `wikipedia_from` from the first round onwards and kept the earliest round that reads and passes the bracket check. The seed records the first round actually kept. Before that, a season seed fixes the few clubs an article writes under an old name that has no article of its own, with `wikipedia_qids`:

- `Vitesse Arnheim` → Vitesse
- `Arsenal de Braga` → S.C. Braga
- `Associação Académica de Coimbra–O.A.F.` → Académica
- `Sporting de Pombal` and its spellings → Sporting Clube de Pombal
- `S.C. Coimbrőes`, a misspelling → S.C. Coimbrões

Three seasons start later than the spike found, because of errors in the article:

- KNVB Cup 1900-01: a semi-final reads `RAP Amsterdam v RAP Amsterdam`, so only the final is kept.
- KNVB Cup 2008-09: a second-round row reads `PSV Eindhoven v PSV Eindhoven`, so the season starts at the third round.
- Taça de Portugal 2011-12: the fifth round links the Madeiran C.D. Ribeira Brava to the Cape Verdean club of the same name, so the season starts at the quarter-finals.

### D4. openfootball names without a Wikidata item

openfootball's 2024-25 files name about 110 clubs each. Each is matched to the club the season's Wikipedia article links, by QID, and checked by hand where the names differ. 16 clubs have no article, such as `DAW Schaijk` and `SC Régua`. They are seeded with only their openfootball spelling and country. `TeamSeed` already allows that: a team needs a spelling or a QID. The seed test's cap on teams without a QID (add-domestic-cups D4) rises from 64 to 80: 7 Dutch clubs and 9 Portuguese ones.

- *Alternative:* leave 2024-25 out until every club has an item. Rejected: it's the only season with dates, and the unmatched clubs only play the early rounds.

## Risks / Trade-offs

- **[A name-only club gets an item later]** → Then it gets a QID in its seed, as any team does. Its matches stay attached to the same team.
- **[A wrong QID in an article]** → the new clubs were checked against Wikidata's country and type. Every one is a football club in the country its cup implies, except the colonial-era clubs of the 1960s Taça de Portugal, whose countries come from Wikidata.
