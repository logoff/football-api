## Context

A box goal carries its scorer's article (`BoxGoal.article`), and a season with squads resolves those articles to QIDs to find the squad entry (scorers-from-match-boxes D3). Club competitions have no squads, so their goals keep only the written name. The identity pass (`assign_people`) builds people from squad and coaching entries alone, and deletes a person left without entries. The search view lists players only through squad entries.

## Goals / Non-Goals

**Goals:** link every box goal whose article has a QID to one person; keep that link stable across syncs; let those people be found.

**Non-Goals:** goals from openfootball files (865 unlinked, no article to go by); scorers of league seasons, which neither source lists match by match; fetching names or dates of birth from Wikidata.

## Decisions

### D1. Resolve every season's scorer articles

`read` resolves the box scorers' articles of every Wikipedia season, as it does its clubs', through the frozen title seed, so a sync makes no live lookups; `just wikipedia-qids` adds the new titles. The resolved titles join the season's fingerprint (pinned-wikipedia-qids D3), so a season syncs again when one of them changes QID. The Dutch template boxes pass their goals' articles too (they passed none).

*Alternative:* resolve QIDs live at sync. Rejected: the seed exists so that a page edit or a disambiguation can't change the data unnoticed.

### D2. The goal keeps its QID and article

`goal` gains `scorer_qid` and `scorer_article` (the title-seed key). They are written for a box goal whose article has a QID and that no squad entry of the season links, and are null otherwise. A squad link (by QID or by name) comes first, as now: it is the season's own record of who played.

### D3. Each scorer QID is one person

After grouping the entries, `assign_people` takes each `scorer_qid` of the goals:

1. a QID a squad or coaching group holds is that group's person;
1. otherwise it is a **scorer person**: the person that holds the QID's Wikidata reference and has no entries, or a new one.

A scorer person's `display_name` is the article its goals link most often, without a trailing disambiguation in parentheses, the alphabetically first on a tie; its other fields are null. It holds the QID's Wikidata reference. A scorer person whose QID a group now holds becomes an alias of that group's person, so its UUID still resolves.

*Alternative:* scorer people as entries of the grouping. Rejected: grouping is about squad lists; a QID already says who a scorer is, with nothing to group.

### D4. Goals follow their QID

Every goal with a `scorer_qid` points at that QID's person and has a null `scorer_name`, set by one statement that changes only the rows that differ, so an unchanged run writes nothing. A season's sync keeps a goal's existing link while its QID stays the same.

### D5. Search and seasons

The `search_name` view lists a player from their goals as well as their squads: names are the display name, and the seasons, first and last year, are those of the squads and of the goals' matches together.

## Risks / Trade-offs

- [The box links the wrong article, or a disambiguation page] → a disambiguation page has no QID in the seed (null), so the goal keeps its name; a wrong article is Wikipedia's error, fixed by repinning, as for clubs.
- [The seed grows by many thousand lines] → it is one line per title, and only `just wikipedia-qids` writes it.
- \[A scorer person's name is the article's title, e.g. `Raúl` rather than his full name\] → it is what the boxes link; Wikidata names are a later change.
