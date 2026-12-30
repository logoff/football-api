# Design

## Context

`parse_italian_boxes` reads `{{Incontro di club}}` and `check_ties` checks a box season's knockout ties by date (`coppa-italia-from-italian-wikipedia` D1, D3). The 14 articles added here fail three ways: a date form the reader doesn't take, a readmitted club, and links to items the other sources don't use.

## Goals / Non-Goals

**Goals:** every Coppa Italia season whose Italian article boxes its matches read from it, the way the 36 before.

**Non-Goals:** 1922 (Audace Livorno has no item); clubs without an item in general; the seasons whose Italian article boxes only the final; the awarded matches `awarded.yaml` lacks.

## Decisions

### D1. Readmitted clubs

`wikipedia_readmitted` maps a club's QID to the page's reason. In `check_ties`, a tie whose two clubs both play again passes when exactly one of them is listed, and the listed one counts as not playing again; an entry no tie needs fails the season, so a stale one can't hide a club under two items. A rule that lets a loser play on would also let a club under two items through, which is what the check is for.

### D2. Years

`Anno`'s leading four digits are its year, so a link or a time zone after it reads. A `Giornomese` may close with the year (`17 agosto 2000`); when it and `Anno` differ, the box fails, as any date that doesn't read does.

### D3. The seasons

The 14 seasons are pinned on `it` at their current revisions. In the seed:

- **Rounds:** 1970-71's `Spareggio di qualificazione`, two group winners playing for the last quarter-final place, is `Qualifying`; 2004-05's `Primo turno eliminatorio`, after its groups, is `Round 1`.
- **Readmitted:** Alessandria (Q16348) in 1958-59.
- **Clubs:** `wikipedia_qids` maps today's Virtus Lanciano to Lanciano (Q8648) in 2005-06, as Cesena FC to AC Cesena, and AC Juve Stabia to SS Juve Stabia (Q6748) in 1999-00, so the club keeps one record across the sources.
