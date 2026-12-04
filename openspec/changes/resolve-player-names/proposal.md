# Proposal

## Why

Goals and match events link to a player only when the source name matches exactly one squad member. That fails more often than it should. Measured on the synced database on 2026-12-04:

- **Goal scorers:** 43 of the 4,128 goals in seasons with squads have no player (about 1%).
- **Events in those seasons:** 265 line-up entries, 39 substitutions and 28 cards have no player.

Looking at the 43 goals:

- **Both teams are searched (8 goals).** A scorer is compared with both squads, so a bare surname is ambiguous whenever the other team has one too. `Rodríguez` for Argentina v Uruguay meets Guido Rodríguez and Uruguayans. Against the scoring side alone (the other side for an own goal), `Rodríguez`, `Gómez`, `Díaz`, `Córdoba`, `Mæhle` and `Kjær` each find one player.
- **Spelling differences between files (about 15).** Examples: `Hadi Aghily` and `Hadi Aghili`, `Marc Degryse` and `Marc De Grijse`, `Haminu Draman` and `Haminu Dramani`, `Fryedryk Szerfke` and `Fryderyk Scherfke`, `Akaydian` and `Samet Akaydin`. Match verification already pairs such names by a close spelling. Resolution doesn't.
- **Names in reverse order (8).** `Mueller Thomas`, `Belaili Mohammed`, `Ben Youssef Fakhreddine`.
- **Given name only (3).** `Vinícius` (Vinícius Júnior) and `Fabián` (Fabián Ruiz).
- **Letters that NFKD doesn't fold.** `æ`, `ø`, `ł` and `ß` become spaces in the comparison key. Match verification already maps them (`æ` → `ae`).
- **Not decidable from the names (5).** `Silva` (António or Bernardo, Euro 2024), `Carlos Tenorio` (the squad lists `Tenorio` and `Edwin Tenorio`), `Hamdou Elhouni` (listed as `Hamdou Mohamed`), and `N.N.`, which is no name at all.

## What Changes

- **One resolver for goals, line-ups, substitutions and cards.** A source name is compared with one side's squad: the scoring side for a goal, the other side for an own goal, and the event's own side for line-ups, substitutions and cards. It tries these steps in order, and the first step that finds exactly one squad member decides:
  1. the same name, ignoring case, accents, punctuation and spaces (as today)
  1. the same surname, aligned from the end, with abbreviations (`La. Martínez`, as today)
  1. the same words in any order (`Mueller Thomas`)
  1. a single word that is the first word of one squad name (`Vinícius`)
  1. a single close spelling: at least as alike as match verification requires, and clearly closer than any other squad member (`Hadi Aghily`)
- **Better folding.** The comparison key maps the letters NFKD leaves alone (`æ` → `ae`, `ø` → `o`, `ł` → `l`, `ß` → `ss`…), as match verification does. Person identity uses the same key, so `Mæhle` and `Maehle` become one person.
- **Overrides.** `seeds/players.yaml` gains `names`: a source spelling for one team-season and the squad entry it names, with a source. Examples are `Carlos Tenorio` → `Tenorio` (Ecuador 2006) and `Hamdou Elhouni` → `Hamdou Mohamed`. They apply to goals and events alike.
- **Left unresolved on purpose.** A name that matches two squad members (`Silva`), and names that aren't names (`N.N.`).
- **Out of scope: restoring accents** for players who appear only in World Cup and Club World Cup files (`Angel Di Maria`, where no Euro or Copa América squad gives the accented spelling). That needs another source, probably Wikipedia's squad articles, which would also give Wikidata QIDs for players and coaches. It's a separate change with its own spike.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `matches`: goal scorers resolve against the scoring side's squad, with the shared resolver.
- `match-events`: event player resolution gets the new steps, the better folding and the overrides.
- `ingestion`: `seeds/players.yaml` gains `names` overrides.

## Impact

- **Code:** name matching moves into `ingestion/openfootball/names.py` (`words`, the letter table and the similarity from `events_check.py`), so resolution and verification share it. The resolver goes in `sync.py`, the seed in `seeds.py`, and `people.py` uses the new fold.
- **Data:** more goals and events link to players. Person grouping may join a few more entries (letters that now fold).
- **Docs:** README (player links and known gaps).
