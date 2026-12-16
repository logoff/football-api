# Design

## Context

See proposal.md. `parse_match_boxes` reads the rendered Parsoid HTML of each pinned revision. `merge_boxes` keeps one box per (date, home, away) across a season's pages, and `read_season` turns boxes into `ParsedMatch`es, whose `goals` and `goals_listed` the sync already stores as for openfootball.

## Decisions

### D1. Scorers from the rendered scorer cells

`fhgoal` and `fagoal` cells are split into lines at `<br>` and list items. In each line:

- **The name:** the first non-file link's text, with its title as the scorer's article, or else the line's text without icons.
- **The goals:** each `fb-goal` icon's text, split at commas, gives one goal per item. The minute is `N'` or `N+M'`, missing for a bare icon or a half (`2T`). `pen` marks a penalty and `o.g.` an own goal.
- **Golden and silver goals:** their icon isn't `fb-goal`, so the text after it is its minute.
- **What isn't a goal:** card and substitution icons are skipped with their minutes.
- **Unknown scorers:** a name of `?` or `Unknown` means none.

A box's goals stand only when each side lists as many as its score. An awarded score is not goals, so an awarded box has none. On merging copies, the first that lists scorers gives them; so does a later box that `read_season` drops as the same match, with its sides swapped back if needed.

*Alternative:* the template parameters (`goals1`, `goals2`) in `data-mw`. A transcluded box carries no parameters, though, and `{{goal|1T||2T}}` and the golden goal templates would each need their own rules. The rendered HTML is the same for all of them.

### D2. Scorer coverage stays the season's

After the sync flags awarded matches, a Wikipedia season keeps scorers only when every played, non-awarded match lists them. Otherwise none does, and `scorers` coverage is `none`. A season-level `full` then still means that every goal of every match is there, as for openfootball seasons.

*Alternative:* a `partial` coverage value. That would change the API for few seasons: the incomplete ones are mostly domestic cups with tables.

### D3. Link by the scorer's QID first

For a season with squads, `read_season` resolves the scorer articles through the title seed, as it does for clubs, and stores each QID on the `ParsedGoal`. The sync links a goal to the scoring side's entry with that QID (the other side's for an own goal), then falls back to the name steps. A QID two entries of one squad share links neither. Club seasons have no squads, so they don't look titles up and their seed stays as it is.

### D4. Forfeits that boxes don't flag

Four boxes give a forfeit's 0–3 without `awd.`. They are Partizani v Benfica 1987-88 and Lazio v Barcelona 1975-76 (not played), and Ajax v Austria Wien 1989-90 and PAOK v Paris Saint-Germain 1992-93 (abandoned). They go into `seeds/awarded.yaml` with RSSSF as the source. That flags them `awarded` and lets their seasons keep scorers.

## Risks / Trade-offs

- [A wrong but complete scorer list] → It can't be checked; a list must at least add up to the score.
- [Seasons kept out by one box] → Copa América 1949 (one box lists a goal too few) and two Cup Winners' Cup seasons. The README lists them.
- [Sync time] → About 50,000 more goal rows in the full sync.
