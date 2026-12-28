# Design

## Context

Euro and Copa América seasons store matches, scores, goals and squads (players with Wikidata items, from the Wikipedia squads articles), but no line-ups, substitutions or cards. Line-ups and cards come only from openfootball `-full` events files today (`events:`), plus the sendings-off of Dutch Wikipedia boxes.

A spike on 2026-12-28 compared three sources:

- **English Wikipedia's line-up tables**, which `parse_match_boxes` already reads into `MatchBox.lineups` for the events check. They cover 685 of the 1,302 played matches. They give on and off minutes, not who replaced whom: 1,044 of 4,006 substitutions share their minute with another change on the same side.
- **German Wikipedia's `{{Fußball Gruppenspiel}}`**, the one match template of its Euro and Copa América pages (794 matches). `HEIM SPIELER` lists the starters by formation line (`–`), commas within a line, `{{Kapitän}}`, and substitutions in brackets after the player they replaced. A chain is `Nelson Valdez (74. Roque Santa Cruz, 81. Oswaldo Martínez)`: Santa Cruz replaced Valdez, then Martínez replaced Santa Cruz. Cards are in `HEIM GELBE KARTEN` / `HEIM ROTE KARTEN` as `Giroud (69.)`, by the name the page uses, comma-separated. Some Copa América editions instead mark `{{Auswechslung|82}}` on the starter and `{{Einwechslung|82}}` on the substitute below `'''Reserve'''`.
- **Portuguese and Italian Wikipedia**: the same tables as English Wikipedia, or no line-ups.

German coverage per season:

| Seasons                                 | Templates                                   | Substitutions                                                       | Cards                                               |
| --------------------------------------- | ------------------------------------------- | ------------------------------------------------------------------- | --------------------------------------------------- |
| Euro 1960–1976                          | final tournament only (5–9 of 10–13 played) | in brackets (none before 1972)                                      | few; 1972 four without minutes                      |
| Euro 1980–2024                          | every match                                 | in brackets                                                         | with minutes, except 19 in 1980 and a handful later |
| Copa América 1975–1991                  | every match                                 | minutes only; 0–8 matches per season with two changes at one minute | 5–14 per edition: plainly incomplete                |
| Copa América 1999, 2001                 | every match                                 | minutes only; 9–10 matches with a clash                             | 98 of 108 and 115 of 135 without minutes            |
| Copa América 2004–2015                  | every match                                 | in brackets                                                         | with minutes                                        |
| Copa América 2019                       | every match                                 | minutes only; 2 matches with a clash                                | with minutes                                        |
| Copa América 2021, 2024                 | every match                                 | minutes only; 27 of 28 and 32 of 32 matches with a clash            | with minutes                                        |
| Copa América 1916–1967, 1993–1997, 2016 | none                                        | —                                                                   | —                                                   |

## Goals / Non-Goals

**Goals:**

- Line-ups, substitutions and cards for every Euro and Copa América match German Wikipedia's templates give, reproducibly.
- No substitution stored whose pairing is a guess.
- Coverage that says which seasons have every match and which only some.
- An accuracy figure: the stored events compared with English Wikipedia's tables for every season filled.

**Non-Goals:**

- Other competitions with German templates (World Cup already has events files; club competitions later).
- Referees, attendance, goals or assists from the templates.
- Copa América editions without templates.

## Decisions

### D1. Pinned German pages

A season gains `lineups_wikipedia`: `pages`, the German pages holding its templates pinned to revisions (each `{title, revision, wiki: de}`), and optionally `cards: partial` (D6). Sync reads them through the revision store, as other pins. A season with `events` (an openfootball events file) can't have them: the seed load fails.

Alternative: English tables with guessed pairings. Rejected by the user.

### D2. Reading the template

`parse_lineup_templates(html)` reads each `{{Fußball Gruppenspiel}}` from Parsoid's `data-mw`, like `parse_template_boxes`:

- `DATUM`: `10. Juni 2016` (time and notes after it ignored), read as a day.
- `HEIM SPIELER` / `GAST SPIELER`: the part before `'''Reserve'''` gives the starters. They are split into lines at `–` and into players at commas outside brackets. Each player is the article its link names (the link's text as their name) or its plain text; `{{Kapitän}}` marks the captain. A bracket after a starter holds its substitution chain: `minute. player` items, comma-separated, each replacing the previous one. Minutes read `77.`, `90.+4′` or `90+4`.
- `{{Auswechslung|m}}` on a starter and `{{Einwechslung|m}}` on a player below `'''Reserve'''` give minutes only. A reserve without `{{Einwechslung}}` didn't play.
- `HEIM GELBE KARTEN`, `HEIM GELB ROTE KARTEN`, `HEIM ROTE KARTEN` (and `GAST …`): comma-separated `name (minute.)`, `name` alone when no minute is given.

Other templates in those fields (`{{Torvorlage}}`, flags) are ignored.

### D3. Pairing a template with a match

The template's sides have no team article to resolve: Euro pages write the names unlinked, and flags use German codes. Players do: each starter's article resolves to a Wikidata item through `seeds/wikipedia_qids.yaml` (key `de:<title>`), and the season's squads hold their players' items (`ctx.qids`).

A template pairs with the one played match within a day of its date for which both sides' starters mostly belong to the teams' squads. That means at least 6 of each side's starters, as home v home or, with the sides swapped, home v away. A starter belongs by their article's item, else by their name under the event player resolution rules: many Copa América players have no German article, so their links carry no item (Copa 2004 sides reach 2 to 5 by items alone). Among several candidates, the one with the most such starters wins; a tie pairs none. A match takes at most one template: a page that repeats a match (the main article and a sub-article) gives the first one in pin order. A template pairing no match is logged and skipped.

Alternative: map German team names or flag codes to teams. Rejected: a table to curate, with historic codes (`BRD`, `URS`, `TCH`).

### D4. Events of a paired match

- **Line-ups:** the starters in order, `line_index` the 1-based line, `is_captain` from `{{Kapitän}}`. Then every player who came on, as `SUBSTITUTE`, in order of coming on.
- **Substitutions:** in brackets, each item is one substitution, with the player before it going off. With minutes only, a starter's `{{Auswechslung|m}}` pairs with the side's one `{{Einwechslung|m}}` when no other change of that side has minute `m`. A match with any change it can't pair that way stores no substitutions at all, though its substitutes still appear in its line-ups. A half-paired list would read as complete.
- **Cards:** `GELBE KARTEN` are `YELLOW` and `GELB ROTE KARTEN` `SECOND_YELLOW`. In `ROTE KARTEN`, a player already booked in the match gets `SECOND_YELLOW`, and anyone else `RED`. The name resolves to one of the side's players in the template by the event player resolution rules, else to one of the squad's other players (a booking on the bench), named as the squad lists them. A card naming one of the team's coaches in the squads article (`Trainer Spalletti`) is no player's and is skipped. A card without a minute, or naming none of them, is left out, and the season's cards become `partial` (D6).
- **Players:** an entry links to the squad member whose item its article has, then by the event player resolution rules over the squad, as box goals do. The name is stored as the template writes it.
- **Source:** `match.events_source` is `Wikipedia` for a match with events from the template, null otherwise.

### D5. Attribution

A match with `events_source` Wikipedia carries license `CC-BY-SA-4.0`, as one with goals from boxes does. The season's source gains an `also` entry with part `lineups`, publisher `Wikipedia`, license `CC-BY-SA-4.0` and the German pages, at their revisions.

### D6. Coverage

`coverage` (lineups, substitutions) gains `partial`; `cards` coverage gains `partial` too. Counted over the season's played matches that aren't awarded:

- `lineups`: `full` when every one has a line-up, `partial` when some do, `none` when none do.
- `substitutions`: `none` when no match stores any; `full` when every one has a line-up and none dropped its substitutions (D4); otherwise `partial`.
- `cards`: `none` when no match stores any; `full` when every one has a line-up, no card was left out (D4), and the seed doesn't say `cards: partial`; otherwise `partial`. `cards: partial` is set by hand for Copa América 1975–1991, whose templates list 5–14 cards per edition.

Events-file seasons keep their rule (`full` or `none`).

### D7. Pinning tool

`just lineup-pages [QID [label]] [--write]` finds, for each season of the competition, the German article from Wikidata's sitelink of its English article (`wikipedia` or the first `wikipedia_source` page). Its pages are that article and its sub-pages (`<title>/…`) that hold a template. It records their current revisions and prints the block; `--write` inserts it into the season's seed. `just wikipedia-qids` then adds the player titles the new revisions link.

### D8. Events check

The events check runs for seasons whose `lineups` coverage isn't `none` (today only `full`). For a Wikipedia season with `lineups_wikipedia` (Copa América 1975–2019, Euro 1984 and 1992), it compares the events with its own pinned English pages' tables: events statuses only, no result or goals statuses, as those are the season's source. The rule that Wikipedia seasons aren't verified becomes: not against the Wikipedia they come from. Two known gaps aren't differences: a side whose substitutions weren't stored (D4) has its roles compared, not its substitution minutes, and in a season with `cards: partial` only the stored cards are compared, as the table's others are the cards the templates leave out.

## Risks / Trade-offs

- [German and English minutes differ by one] → the events check already allows a minute either side.
- [A starter's article has no item, or the squads lack items] → pairing needs only 6 starters a side, found by item or by name; a template pairing nothing is logged.
- [Red card after a booking read as a second yellow when it was a straight red] → rare; the events check reports it.
- [Copa América 2021 and 2024 get almost no substitutions] → honest `partial`; stated in the README.
- [German Wikipedia throttles fast] → the pins are fetched once into the revision cache; the tools pause between requests.

## Migration Plan

`partial` is added to the `coverage` and `card_coverage` enums, and `match.events_source` (nullable) is added. Both are additive; the next sync fills them.

## Integration

A local sync of both competitions with verification (2026-12-28), after the fixes it led to (pairing by name, `GELB ROTE KARTEN`, bench and coach cards, the events check's two gaps, two-letter weekdays in openfootball's Euro 2008 file, which had put its knockout matches on June 18):

- **Pins:** 48 seasons, 110 German revisions: every Euro (17) and the Copa América of 1916 to 1939 (15 editions), 1975 to 1991 (6) and 1999 to 2024 (10). 5,417 German titles were added to the title map, 981 without an item.
- **Filled:** 907 matches (387 Euro, 520 Copa América) with 24,470 line-up entries, 3,836 substitutions and 2,519 cards. 80 line-up entries, 18 substitutions and 4 cards are unlinked. One template pairs with nothing (Copa América 1922).
- **Coverage:** line-ups `full` in 43 seasons and `partial` in 5 (Euro 2004, Copa América 1922, 1923, 2015, 2016). Substitutions `partial` where minutes clash (Copa América 1975 to 2001, 2015, 2016, 2019 to 2024) and `none` where the templates list none (Euro 1960 to 1968, Copa América 1916 to 1929). Cards `full` in Euro 1976, 1992, 1996, 2008, 2016, 2021 and Copa América 2004, 2024.
- **Events check:** 514 of 669 compared matches agree (77%), 238 have no English table and 6 have only one. The differences are mostly minutes two or three apart (Euro 1984 and 1988, Copa América 2004 and 2011), cards one Wikipedia lists and the other doesn't, and a few line-ups that differ in a player.
- **By hand:** the Euro 2024 final has its seven substitutions, the captains Morata and Kane and the four bookings of the German page; Euro 2016's France v Romania gives Payet's 90+4' change to Sissoko.
