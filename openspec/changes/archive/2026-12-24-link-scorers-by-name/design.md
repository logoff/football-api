## Context

`sync_goals` links a goal to a person by the scoring side's squad (match-events: Event player resolution) or, for a box goal, by its article's QID (link-box-scorers-by-qid). League seasons have no squads, so their goals keep `scorer_name`, and `/v1/scorers` groups those by name and team. openliga's abbreviated names and openfootball's full ones never meet, and none of them meets the person who scored the same player's World Cup or Champions League goals.

A spike on the local database (13,773 unlinked goals, 28 of them in team-seasons with a squad):

| Step                                                        | Goals |
| ----------------------------------------------------------- | ----: |
| A person known at the scoring club within 10 years          | 2,297 |
| A person known anywhere within 10 years (two or more words) | 3,234 |
| The club's one full spelling of an abbreviated name         | 1,259 |
| Several candidates (left as they are)                       |    78 |
| No candidate, or a one-word name not found at the club      | 6,877 |

The second step was checked by its most frequent results (`S. Guirassy` → Serhou Guirassy, `N. Füllkrug` → Niclas Füllkrug, `A. Plea` → Alassane Pléa, `S. Becker` → Sheraldo Becker) and its ties (`R. Vargas`: Ronald and Ruben; `C. Günter`: Chris Gunter and Christian Günter), which stay unlinked.

## Goals / Non-Goals

**Goals:** one tally line per player across spellings; league goals joined to the person of the player's other goals where the data can tell.

**Non-Goals:** club rosters as a new source; linking one-word names outside the club (`Müller`); goals of team-seasons with squads (their unresolved names were left unlinked on purpose by resolve-player-names); line-ups, substitutions and cards.

## Decisions

### D1. A pass after the identity pass, over every season

A player's spellings and the people they match come from many seasons and competitions (Kane's Bayern goals in openliga, the 2025-26 file, Champions League boxes, England squads), so the pass can't run inside one season's sync. It runs after `assign_people`, in the same transaction, over all goals, and writes only the goals whose link or name differs.

### D2. The goals it decides

A goal without a QID whose scoring side (the other side for an own goal) has no squad entries in the match's season. A box goal with a QID already has its person; a goal of a team-season with a squad is the squad's to resolve.

### D3. Candidates that don't depend on earlier runs

A person is known at a club in a year through a squad entry for that club and season (its listed name and the person's name), or through a goal for that club linked by squad or by QID (the person's name). A goal linked by this pass never makes its person a candidate. Otherwise a goal linked by its club's name in one run would make a shorter spelling match the next run. The goal's year is its season's start, else its kickoff's; a squad entry's is its season's.

### D4. Steps, each needing exactly one

A name matches a candidate spelling when they are equal after folding, or by `short_name_matches` (each token aligned from the surname, equal or an abbreviation: `H. Kane`, `Harry Kane`). In order:

1. People known at the scoring club within 10 years (the year-less window, people D4) with a matching spelling.
1. For a name of two or more words: people known anywhere within 10 years with a matching spelling. A surname alone is too common across clubs (`Müller`).
1. For an abbreviated name (a token ending in `.`): the club's full spellings within 10 years among these goals' source names (two or more words, none abbreviated) that match, compared folded. Exactly one makes the goal's `scorer_name` that spelling, unlinked.

The first step that finds one person or spelling decides. One that finds several stops, and the goal keeps its source name.

### D5. The source spelling in its own column

The pass derives a goal's `scorer_player_id` and `scorer_name` from what its source wrote, so that stays: `goal.scorer_listed_name`, written by `sync_goals` for every goal that names a scorer. A goal the pass links has `scorer_name` null, as a squad-linked goal does. The migration fills the column from `scorer_name` for goals without a player; goals with one get it at their next sync, and the pass only reads it for goals no squad or QID links, which have it.

### D6. Merges carry goals in every season

`_repoint_events` repoints a moved entry's goals in that entry's season only, and a person merged into another is then deleted. A goal linked by name to that person in another season would block the delete, so a merged person's remaining goals move to the person they merged into. The name pass then rechecks them anyway.

## Risks / Trade-offs

- A wrong person across clubs: step 2 trusts a unique two-word match within ten years. A namesake at a club with no squads or QIDs in the data can't be told apart. → Ties stay unlinked; the README says goals of seasons without squads link by name.
- Results move as data grows: a new squad can add a candidate and turn a link into a tie. → That is the rule applied to the data at hand; each run is deterministic from the stored data.
- The pass reads all unlinked goals and candidates each run, a few tens of thousands of rows. → Cheap next to the sync.
