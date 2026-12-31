# Design

## Context

A box season (`wikipedia_layout: boxes`) reads a local Wikipedia's matches as boxes, labels rounds from headings, checks ties by date, and takes from English pages only the rounds the local pages lack (`copa-del-rey-from-spanish-wikipedia` D3). In French and Portuguese pages a round with a club the season can't name is left out with the rounds before it (`coupe-de-france-from-french-wikipedia` D2).

Dutch Wikipedia's KNVB Cup articles give most seasons from 1935-36 to 2011-12 as results tables, `Datum | Wedstrijd | Uitslag | Scoreverloop`, a row per match with each goal's running score, and the seasons from 2012-13 as `{{Footballbox2}}`; finals are `{{Footballbox}}`. English Wikipedia gives most seasons from 1970-71 to 2006-07 only as their final.

## Goals / Non-Goals

**Goals:** every KNVB Cup season whose Dutch page adds matches, dates or scorers read from it, as far back as its rounds can be checked.

**Non-Goals:** the earlier table forms (`Thuis | Uitslag | Uit`, before 1935-36); seasons whose rounds don't check (an intermediate `Tussenronde` between numbered rounds, ties whose clubs both or neither play on), which stay on English Wikipedia; shoot-out scores the tables don't give; 2025-26 and later, in progress.

## Decisions

### D1. Dutch tables and boxes

`parse_dutch_cup` reads each table whose header is `Datum | Wedstrijd | Uitslag | Scoreverloop`, a match per row, and each `{{Footballbox2}}`, `{{Footballbox}}` and `{{Footballbox collapsible}}` of the page, as the boxes of the other wikis. The match cell is `Home – Away`, split at the dash between the clubs (also a hyphen beside a link, `Roda JC'''- sc Heerenveen`), each club the article it links, else the name it shows. The score cell gives the full-time score first, `n.v.` for extra time and `n.s.d.` for a golden goal; a shoot-out is read when the cell or a box's note gives its score (`(4 – 3 pen.)`), and a row that says only that a club won on penalties is a draw after extra time without one. `Vrijgeloot` (a bye), a withdrawal, `Afgelast` and `Verboden` (2019-20's final, not played) are no match; a row whose goal cell says `Reglementair` is an awarded match. Goals come from the running score: each goal raises one side's count, which is the side it counts for, so an own goal (`e.d.`) is listed under the side it benefits; the goals count only when the running score reaches the full-time score one goal at a time. Headings read as English rounds (`dutch_round_label`): `Eerste ronde` and `1e ronde` as `Round 1`, `Tweede kwalificatieronde` as `Qualifying round 2`, `Groep 13` as a group, `Achtste finales`, `Kwartfinales`, `Halve finales`, `Finale`, and wrappers (`Wedstrijden`, `Hoofdtoernooi`, `Groepsfase`, `Knock-outfase`) and replays saying nothing.

### D2. Clubs without a link

The rule of `coupe-de-france-from-french-wikipedia` D2 applies to Dutch pages too: the 1940s pages show most amateur clubs without a link, so those seasons keep only their last rounds.

### D3. The seasons

The Dutch page is each season's first pin, in the seasons where it gives more matches than are stored; seasons English Wikipedia has no article for are added. A season whose Dutch rounds don't check stays on English Wikipedia. Red links get the treatment of the French and Portuguese ones.
