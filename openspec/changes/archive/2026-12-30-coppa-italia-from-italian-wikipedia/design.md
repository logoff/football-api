# Design

## Context

Cup seasons from Wikipedia are read by `read_season` from English match boxes and results tables, labelled by their section headings, and checked with `check_bracket` from their `wikipedia_from` round. League seasons already read other wikis (`wiki: it`, `nl`, `es`, `pt`), and Dutch Wikipedia's `{{Footballbox2}}` from the template's parameters in Parsoid's `data-mw` (`wikipedia_layout: boxes`, league-only). Italian Wikipedia's cup articles box their matches in `{{Incontro di club}}`.

## Goals / Non-Goals

**Goals:** the Coppa Italia's seasons from Italian Wikipedia where it boxes every match, with their dates and scorers, the clubs resolved to the seed's identities, and a check that catches a club two articles name.

**Non-Goals:** referees, attendances, grounds and line-ups the boxes also give; 1922 (below); seasons whose Italian page boxes only the final; other cups.

## Decisions

### D1. The box

`parse_italian_boxes(html, start_year)` reads each `{{Incontro di club}}`:

- **Date:** `Giornomese` (`6 settembre`) and `Anno`. Without `Anno`, the season's first year from July, else the next. A box without `Giornomese` is undated; one that doesn't read fails the season.
- **Clubs:** from the template's top row, home in its second cell and away in its fourth, each the article it links. Matching `Squadra 1` against link texts fails, as the template shows the name a club had that season (`Genova 1893` for `Genoa`), and taking the first links fails too, as the city before them is linked. A cell without a link, or with a red link, is the name it shows: its QID must come from `wikipedia_qids`, keyed by that name (1922's Audace Livorno).
- **Score:** `Punteggio 1` and `2`; `Supplementari` marks extra time, `TiriExtra: rig` a shoot-out with `PuntiTiriExtra 1` and `2`, and `{{tavolino}}` in `Note` an award.
- **Scorers:** `Marcatori 1` and `2`, a line per scorer with `{{Goal|69|rig.}}`: `rig` a penalty, `aut` an own goal, listed under the side it counts for, as English boxes list them. As many as the score, or none.
- **Misdated boxes:** `wikipedia_redated` lists a box by the date it gives and the clubs it shows, with the date to read and why. A year outside the season can't be corrected by rule, because finals ran into the next autumn (1959-60's in September 1960, 1963-64's in November 1964). An entry no box matches fails the season.

### D2. Rounds

Headings read as English rounds: `Primo turno` to `Sesto turno` are `Round 1` to `Round 6`, `Girone 7` and `Gruppo B` are groups, `Sedicesimi`, `Ottavi` and `Quarti di finale`, `Semifinali` and `Finale` the knockout rounds, `Finale 3º posto` the third-place match, `Qualificazione…` a qualifying round, and `Gruppo finale` `Group stage, last round` (a group named `Final group` would read as the final). Legs, replays and wrappers (`Andata`, `Ritorno`, `Ripetizione`, `Spareggio`, `Risultati`, `Tabellini`, `Calendario`, `Fase finale`, …) are dropped. A box under headings that name no round takes its own `Turno` without its leg (`Quarti di finale - Andata`), as 1979-80's knockout rounds under a bare `Tabellini`. A heading in `rounds` gives its label instead; one that still names none fails the season, naming it. 1969-70's play-off between two clubs level in a group is `Round 1 / Group play-off`.

### D3. Ties by date

`check_bracket` counts each round's ties against the next round's clubs, which fails here: clubs join in later rounds, and 1962-63 to 1966-67 play a qualifier between rounds for some of the first round's winners. `check_ties` goes by date instead: after a knockout tie's last match, exactly one of its clubs plays again. Groups, qualifying rounds, play-offs, the final and the third-place match aren't ties, though a group's or a qualifier's matches count as playing again. A third-place match or a play-off for a European place (1998-99's for the UEFA Cup) doesn't count as playing on, and a tie with an undated match isn't checked. The check names the tie, its clubs and their QIDs. While the seed was built it stopped seasons at clubs not yet mapped, and at the two misdated boxes.

### D4. Scorers match by match

A Wikipedia season keeps its box scorers only when every match lists them (scorers-from-match-boxes D2). Here that would drop 17 seasons' scorers for a few boxes each, about 2,400 goals. An Italian box cup season keeps each box's scorers on its own instead: its `scorers` coverage is `partial` when some don't list as many as the score, as an openliga season's is. An awarded or unplayed match keeps none. Leagues and English cup seasons are unchanged.

### D5. The seasons and their clubs

The 36 seasons whose Italian page boxes every match of the season are moved, except 1922, which links 26 clubs that have no QID in the title seed; Wikimedia stopped answering this machine before `just wikipedia-qids` could look them up. The 25 clubs new to the seed are added with the name the boxes show. Italian Wikipedia's articles on Ancona (1905 to now), Messina (1947–1998 and 1928–1940), Valdagno and Siracusa (1924) are other items for clubs the seed has, and become their `reference_wikidata`. Its Cesena FC (2018) stands for AC Cesena, as English Wikipedia and the seed have it, so the 23 seasons that link it map the title back in `wikipedia_qids`. Its Cosenza Calcio and Nocerina 1910 are the current clubs' items for the old ones, which the English data also uses in most seasons, so they stay: mapping them back would split each club's cup record.

## Risks / Trade-offs

- **Source disagreements:** the 14 English matches that differ (proposal) now read as Italian Wikipedia gives them. The 1998-99 English rows don't match either leg, and the home and away swaps come with dated boxes.
- **Atletico Catania:** Italian Wikipedia gives Atletico Catania for the Catania of 1997-98's first round, English Wikipedia Catania; the Italian page is kept.
- **Lower-division clubs:** clubs added from these pages only have the name the boxes show and their QID; no other source lists them yet.
