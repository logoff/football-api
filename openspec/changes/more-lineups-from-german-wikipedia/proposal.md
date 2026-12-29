# Proposal

## Why

German Wikipedia's match templates (`{{Fußball Gruppenspiel}}`) now give the Euro and the Copa América their line-ups, substitutions and cards (lineups-from-german-wikipedia). The same template is on German Wikipedia's pages for more of the seeded competitions. A survey of every seeded competition without line-ups found:

- **AFCON 2008–2025**: every match of each final tournament, on group and knockout sub-pages, as for the Euro. The seasons have squads from Wikipedia, so the templates pair with their matches as they do for the Euro.
- **Club finals**: the Champions League (every season), Europa League (every season), Cup Winners' Cup (almost every season), Conference League, UEFA Super Cup (1997–2025), Copa Libertadores (27 seasons) and Copa Sudamericana (10 seasons). Each season's German article holds one template, its final's (two for a two-legged final).
- **Nothing** for the Club World Cup or the Intercontinental Cup. The World Cup already has full line-ups from openfootball.

The club seasons have no squads, so a template can't pair with its match by its players, and its players have no squad entry to link to.

## What Changes

- **AFCON line-ups.** AFCON 2008–2025 pin their German pages. This needs no new code.
- **Club finals pair by club.** A template whose two clubs' articles name the seeded teams of a played match, within a day of its date, pairs with that match. This doesn't depend on squads.
- **Squads from templates.** A season with line-up pages and no squads source takes its squads from its paired templates. Each club's entries are the players its template names, each linked by their article's Wikidata item. The identity pass then joins each entry to the person other seasons already know by that item. The season's `players` coverage is `appeared`.
- **The pinning tool skips qualification pages.** `just lineup-pages` leaves out sub-pages under `…/Qualifikation`. The template of a qualifier never pairs with a final-tournament match.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: Line-up template pairing gains pairing by club. A new requirement covers squads from line-up templates. The Line-up pages tool skips qualification sub-pages.
- `catalog`: Players coverage of squads from line-ups covers squads from templates.

## Impact

- **Seeds:** `lineups_wikipedia` pins on 19 AFCON seasons and 233 club seasons. The player and team articles they link are added to `seeds/wikipedia_qids.yaml` (5,301 titles, with the team articles the Euro and Copa América pages already linked).
- **Code:** club pairing in `template_events.py`, squads from templates in the season sync, the skip in `lineup_pages.py`.
- **Database:** no migration.
- **API:** additive. More seasons have `lineups`, `substitutions` and `cards` coverage `partial` or `full`, and club seasons with a paired final have `players` coverage `appeared`.
- **Not in scope:** other templates than `{{Fußball Gruppenspiel}}`, AFCON before 2008, matches before a final (German Wikipedia doesn't give them).
