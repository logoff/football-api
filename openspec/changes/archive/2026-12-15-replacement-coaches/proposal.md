# Proposal

## Why

The squad files' manager lines were checked against the coaches read from Wikipedia (wikipedia-squads-and-coaches), for every World Cup and Club World Cup edition:

- **Agreement:** 699 of 728 manager lines name a coach we have. Every team-edition with a manager line has a coach and the reverse.
- **Different spellings of one person:** 15 of the 29 disagreements, e.g. Bob Millar / Robert Millar, Pedro Leitão Brito / Bubista, Stephen Clark / Steve Clarke.
- **1930–1958 co-coaches and selection committees:** 10 differ by source (Italy 1954, Czechoslovakia 1954, Hungary 1938, France 1958, …). Wikipedia stays the source of coaches.
- **Replacement coaches we miss:** 3 are coaches who took over during the 1998 World Cup (Mohammed Al-Kharashy for Saudi Arabia, Kim Pyung-seok for South Korea, Ali Selmi for Tunisia). Wikipedia's article names them in a note, `Head coach: Cha Bum-kun (fired after two matches, replaced by Kim Pyung-seok for the final match)`, but the reader drops every parenthesis.
- **Other:** Hekari United 2010 (Tommy Mana / Jerry Allen) is unclear and is left as Wikipedia has it.

A related gap: `Manager: Paul Posa / Ivan Vicelich (interim)` (Auckland City 2025) stores Vicelich as `HEAD_COACH`.

## What Changes

- **Replacements:** a coach note naming a replacement (`replaced by …`) adds a coaching entry for the replacement, as `CARETAKER`.
- **Interim coaches:** a coach noted `(interim)` or `(caretaker)` is `CARETAKER`.
- **Notes stay whole:** commas, slashes and `and` inside a note no longer split names.

Reading all 48 pinned articles changes exactly 4 coaching entries: 3 new caretakers (1998) and Vicelich's role. Coaches go from 791 to 794.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: Coaching entries from squad articles.

## Impact

- **Code:** `ingestion/wikipedia_squads.py` (`_coaches`), plus two parser tests.
- **Seeds:** no changes to seeds or pins.
- **Data:** the 1998 World Cup gains three caretakers, with their QIDs.
