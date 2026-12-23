# Design

## Context

Box leagues (`wikipedia_layout: boxes`) read each `{{Footballbox2}}` from its parameters in Parsoid's `data-mw` (eredivisie-from-dutch-wikipedia D1). The template also has `stadium` and `location`, and its scorer lines hold `{{rode kaart}}` next to `{{goal}}`. Venues today come only from openfootball lines (`@ Stadium, City`), keyed by `(name, city)`. Cards come only from openfootball events files, and a season's `cards` coverage is `full` or `none`.

## Goals / Non-Goals

**Goals:**

- A venue for every Eredivisie match the Dutch boxes give one.
- Sendings-off for 2010-11 to 2017-18, with coverage that says only those are listed.

**Non-Goals:**

- Venues for grid seasons dated from a Dutch page (`wikipedia_dates`, 1959-60 and 1961-62): their matches are matched by fixture for dates only.
- A venue's name over time: one ground keeps one name.
- Venues or cards from English Wikipedia's match boxes.

## Decisions

### D1. A venue is its stadium's Wikidata item

The box's `stadium` is read as the article it links. Its QID comes from the title seed, like a club's, and is the venue's identity, in `external_ref` as source `wikidata`. A box naming no stadium has no venue; a stadium that doesn't link, or whose article has no item, fails the season.

- *Alternative:* the name as written, keyed by `(name, city)` like openfootball. Rejected: 42 grounds would be about 60 venues, split by sponsors, spelling and nicknames.

### D2. Venue names from a seed

A venue is shared by every season played there, so its name can't depend on which season synced last. `seeds/venues.yaml` maps each QID to its `name`, `city` and `country`. The name is the one the most recent pinned season's boxes give the ground most often, and the city is its `location`. A sync sets the venue's name, city and country from the seed. A box season whose stadium has no entry fails, saying which to add. If a venue with the seed's name and city already exists, from openfootball, it takes the QID instead of a second row being made.

- *Alternative:* the ground's current name from Wikidata. Rejected: Den Haag's ground would be named Bingoal Stadion, a name no match here was played under.

### D3. Sendings-off read as `{{sent off}}`

`{{rode kaart|N|…}}` takes the arguments of English Wikipedia's `{{sent off}}`: N bookings, their minutes, then the dismissal's. `0` is a red card, `2` a yellow and a second yellow, `1` a yellow and a red. The player is the scorer line's (its link without a disambiguation, or its text), and the side is the box's column. The one `{{rode kaart|1|87}}` that gives a single minute is a red at 87: a minute that is missing doesn't get a card. Players are resolved by name, as box scorers are.

### D4. Which seasons keep them

A box season keeps its sendings-off only when it keeps its scorers: every match played lists its goals (scorers-from-match-boxes D2). Then its `cards` coverage is `dismissals`. Otherwise it keeps none and its coverage stays `none`. So 2010-11 to 2017-18 keep 516 sendings-off; 1956-57, 1958-59, 1960-61 and 1999-00, whose boxes list neither, keep none. An events file, where a season has one, still wins.

### D5. `dismissals`, its own enum

`cards` coverage gets its own enum, `full`, `dismissals` and `none`, as the PostgreSQL type `card_coverage`. The shared `coverage` type keeps two values, so `dismissals` can't appear on scorers or line-ups. The migration recreates the column's type; its downgrade turns `dismissals` into `none`.

- *Alternative:* store the cards with coverage `none`. Rejected: a client couldn't tell whether a match without cards had none.

## Risks / Trade-offs

- **One name per ground:** a 1957 match at the ground now named Koning Willem II Stadion reads that name, not Gemeentelijk Sportpark. The README says so.
- **Seed upkeep:** a new box season with a new ground fails until the seed has it, which is the same trade the title seed makes.
