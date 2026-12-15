# Proposal

## Why

The Intercontinental Cup (1960–2004), played between the champions of Europe and South America, is the last classic club competition the catalog lacks. european-super-cups-from-wikipedia left it out because it isn't European. openfootball has no data for it. In 2017 FIFA recognised its winners as club world champions, alongside the Club World Cup's.

A spike on 2026-12-15 read every edition article (`<year> Intercontinental Cup`) at its current revision with the existing super-cup reader (D2 of european-super-cups-from-wikipedia):

- **43 editions, 64 matches.** 1975 and 1978 weren't played. Every box has a date and a score.
- **Every format reads as it is.** 1960–1979 were two legs, with a play-off when the legs were split (1961, 1963, 1964 after extra time, 1967). 1973 was a single match in Rome. 1980–2004 were single matches in Tokyo, five of them decided on penalties (1985, 1988, 1995, 2003, 2004) and four in extra time.
- **No new clubs.** Every side links a club already in `seeds/teams.yaml`, through its QID or a `reference_wikidata` (FCSB, 1986).

## What Changes

- **A new competition:** Intercontinental Cup (Q398415), `CLUB`, `INTERCONTINENTAL`, `SUPER_CUP`, with its 43 editions pinned by revision.
- **Labels:** each season is labelled by the edition's year, as its article is, so `1974` was played in March and April 1975, and `1979` in November 1979 and March 1980.
- **Stages:** every match, legs and play-offs alike, has stage `FINAL`, as the UEFA Super Cup's do.
- **No code changes.**

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `catalog`: the Intercontinental Cup joins the in-scope competitions and gets its seasons.

## Impact

- **Seeds:** `seeds/competitions.yaml` gains the competition and its 43 pinned seasons.
- **Docs:** README (competition table, coverage paragraph, sources and licences) and the `openspec/config.yaml` context.
- **Clients:** one more competition, with CC BY-SA data, like the other Wikipedia seasons.
