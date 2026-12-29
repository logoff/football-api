# Design

## Context

`pair_players` pairs the players of one side of one match in rounds: exact name (folded), a single shared name word, shirt number, closest spelling. Each round pairs only what it pairs uniquely, so a doubtful pair is left as two differences rather than guessed. Names that share nothing, like a nickname with no shirt number or `GONZALVO II` for Josep Gonzalvo, stay unpaired.

The stored squad entries (`player_team_season`) of the competitions with line-ups mostly carry a Wikidata item, from the squads articles. Wikipedia's line-up tables link most players' articles, and the pinned title seed (`seeds/wikipedia_qids.yaml`) maps titles to items for the pinned revisions.

## Decisions

### D1. A line-up row records its player's article

`LineupRow.article` is the title of the first link in the player's cell outside the card and substitution templates, or none when that link is a red link or the cell links nothing. Cards and substitution marks link the competition's rules or the other player, and a flag icon (a link around an image) links the player's country, so they are skipped.

### D2. Pairing by item comes first

`pair_players` takes the stored players' items and the items of the rows' articles. Before the other rounds it pairs a stored player and a row with the same item, when that item is unique to both on that side. The later rounds see only what is left. Without items, pairing is unchanged.

*Alternative considered:* pair by item only after the name rounds. A name round can pair wrongly where the item round would pair rightly (two brothers sharing a surname), so the item goes first.

### D3. Seed the pinned pages' player articles

`wikipedia_qids` also reads the line-up articles of the seasons whose match boxes the sync fills line-ups from, and adds their titles to the seed. The verifier looks the items up in the seed; a title missing from it is looked up live and, if Wikidata can't be reached, the check warns once and pairs that season by name.

### D4. `{{Einwechslung|m}}` in a bracket is a minute

Inside a starter's bracket, `{{Einwechslung|m}}` before a player reads as `m.`, in a chain too. Outside brackets the template keeps its meaning of a minute with no pairing (on a reserve).

### D5. An unreadable Wikidata answer is an unavailable endpoint

`verify_qids` raises `WikidataUnavailable` when the answer isn't JSON or lacks `results.bindings`, so the sync logs the error and goes on.

## Results

A local verified sync of the twelve competitions with line-ups, on the current sources, against the nightly of 2026-12-29 (before the change):

| Competition                                                          | Nightly                 | After         |
| -------------------------------------------------------------------- | ----------------------- | ------------- |
| World Cup                                                            | 110                     | 102           |
| Club World Cup                                                       | 12                      | 12            |
| Euro                                                                 | 78                      | 76            |
| Copa América                                                         | 77                      | 77            |
| AFCON, UEFA Super Cup, Libertadores, Sudamericana                    | not yet checked nightly | 57, 10, 14, 2 |
| Champions League, Europa League, Cup Winners' Cup, Conference League | 0                       | 0             |

The pinned pages' player articles added 284 titles to the seed. The 2021 and 2023 Super Cup finals gained 12 and 5 substitutions (D4). What is left are real disagreements: for the World Cup and Club World Cup each was checked against FIFA's match data, and the openfootball errors among them went upstream; for the competitions stored from German Wikipedia, the two Wikipedias disagree and no open source settles them.

## Risks / Trade-offs

- A wrong item on either side (a squad entry linked to the wrong article) pairs the wrong players. The name rounds would also have missed such a pair, and the other differences of that match still show.
