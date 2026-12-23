## Why

Only 8,652 of the 62,989 stored goals (14%) point at a player. The rest, 53,472 of them from Wikipedia match boxes, keep the scorer's name as the box writes it, because a box scorer is linked only through a squad and the club competitions have none. So one player is several scorers (`Müller` for Bayern in one box, `Gerd Müller` in another) and namesakes become one (Gerd and Thomas). The top-scorer lists the API, the MCP server and the showcase site show are then wrong at the top: all-time, `Müller` has 73 goals and Messi isn't in the first five.

Yet 99% of box goals link the scorer's article (11,493 of 11,577 in a sample of 473 cached pages), and the article has a Wikidata QID, which says who the person is.

## What Changes

- Every Wikipedia season resolves its box scorers' articles to QIDs, not only a season with squads. The articles' titles join the frozen title seed (`seeds/wikipedia_qids.yaml`) like the clubs'.
- A goal a squad doesn't link keeps its scorer's QID and article.
- After the identity pass, each such QID is one person: the player of the squad entries with that QID when there is one (Messi's Champions League goals go to the Messi of the World Cup squads), and otherwise a **scorer person** with no squad entries, named after the article. A scorer person keeps its UUID across syncs, and becomes an alias of the squad person if a squad later claims its QID.
- The goal points at that person, and its `scorer_name` is null, as for any linked goal.
- Search finds scorer people by name, and counts a player's seasons from their goals as well as their squads.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: box scorers' articles resolved in every Wikipedia season; player identity includes the people scorers' QIDs name.
- `matches`: a goal's scoring player can be the person of its scorer's QID.
- `catalog`: players are created from squads and from box scorers' QIDs.
- `search`: scorer people are found, with seasons from their goals.

## Impact

- Migration: `goal.scorer_qid` and `goal.scorer_article`; the `search_name` view recreated.
- `seeds/wikipedia_qids.yaml` gains the scorers' articles (`just wikipedia-qids`).
- Every Wikipedia season with box scorers syncs again once, its fingerprint now including the scorers' titles.
- The `/v1/scorers` rankings change for every competition read from Wikipedia: goals of one player join, namesakes split.
- People: some thousands of new players without squads; `/v1/players/{id}?expand=squads` gives them an empty list.
