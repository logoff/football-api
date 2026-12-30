# Design

## Context

`link_scorers_by_name` (link-scorers-by-name) decides each goal of a team-season without a squad, by the scorer name: a person known at the club, or for two or more words at any club, within 10 years; else, for an abbreviated name, the club's one full spelling. What's left keeps a name. The identity pass (`assign_people`) runs just before it and deletes, or makes aliases of, every person without squad entries or a QID's goals.

## Goals / Non-Goals

**Goals:** a stable player for each unlinked scorer name that names someone; served by the API; the two identity fixes.

**Non-Goals:** surnames alone (`Grifo`, `Hansen`, `Temming`; 3,591 goals deployed): two players of one surname at one club are common in cup boxes, and nothing tells them apart. Joining spellings beyond abbreviation (`Treziguet`/`Trezeguet`). Fetching anything new.

## Decisions

### D1. After the name steps, from their outcome

The pass first resolves every goal as before, then groups the goals it left unlinked. A goal the steps link to a known person is never taken from that person, so nothing linked today changes.

### D2. Who is one person

- One club and one folded name, after putting a space after an initial's dot (`A.Plea` is `A. Plea`), of two or more written words: hyphenated surnames (`Choupo-Moting`) count as one word. A gap of more than 10 years between goals starts another person.
- An abbreviated name joins the club's one full name it abbreviates (`V. Grifo`, `Vincenzo Grifo`); with two candidates (`J. Müller`: Jonas, Jan) it stays its own.
- Across clubs: the people of one full name join when their years follow one another (each starts after the last ends, by at most 10 years) and span at most 20, and only when the source abbreviates the name somewhere, at any of those clubs or where an abbreviation was respelled by the name steps. The abbreviation shows the first word is a given name. Without it the cross-club joins were wrong: `De La Cruz` at three South American clubs, `Dos Santos`, `Le Noci`.
- Named by the most written full spelling.

### D3. Marked, stable, retired

Each such person has an `external_ref` (`PLAYER`, source `scorer_name`, its own UUID as id). The identity pass keeps marked people alive; the name pass reuses a marked person's UUID for the group most of whose goals pointed at it (the larger group first, as `assign_ids` does for squads), and creates the rest. A marked person no group takes is deleted after its goals move, as an alias of the person most of them now point at, or without one when they point at none. So an unchanged sync writes nothing, and a later squad or article takes the goals and keeps the old UUID answering.

### D4. The API serves them

`GET /v1/players/{id}` and GraphQL `player(id:)` answer for a person a goal names, with no squads. A coach who never played or scored still isn't a player. This applies equally to the 11,063 people of QID goals alone deployed today.

### D5. A QID of two titles in one squad

`shared_qids` also counts a QID that rows of one section link under two or more titles: two articles of one item are no player's own. One title twice stays, as before (`test_two_rows_linking_one_article_stay_two_people`): the identity pass gives its QID to the one person.

### D6. One Wikipedia name and date of birth

After the existing grouping, people of one team whose entries have the same folded Wikipedia name and the same date of birth join, unless that would give them two QIDs or two entries of one season. The squad files' given names vary (`Alfred`/`Alfie`); Wikipedia's spelling of a team's row, with a date of birth, is the person.

## Risks / Trade-offs

- [Two players of one full name at one club within 10 years] → one person; rare, and the same thing the name steps already assume for respelling. `seeds/players.yaml` can't split goals; if it happens, the fix is in the pass.
- [A name a squad will later know] → the squad's person takes the goals at that sync, and the marked UUID becomes its alias.
- [More people in search] → 777 locally, each a real scorer.
