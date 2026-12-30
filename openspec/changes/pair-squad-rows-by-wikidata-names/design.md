# Design

## Context

`match_strength` (wikipedia-squads-and-coaches D3) scores a row against an entry: 3 for equal folded names (with a shirt number or date of birth that agrees, or no shirt numbers), 2 for equal dates of birth with an equal shirt or a shared name word, 1 for an equal shirt with a shared name word. `match_rows` gives each row its strongest entry when that entry is unique. The Club World Cup squads articles use `{{Fs player}}` rows without dates of birth, so a renamed player there has only the shirt.

The pinned title seed (`seeds/wikipedia_qids.yaml`, pinned-wikipedia-qids) already maps each row's linked article to its item, and the sync never looks a pinned title up. The skip check folds the seed's QIDs for a season's linked titles into its fingerprint (`with_titles`), so a corrected seed entry re-syncs only the seasons that link that title.

## Goals / Non-Goals

**Goals:**

- Match a row to an entry on the shirt number when the row's item is known by the entry's name.
- Keep the sync offline from Wikidata and reproducible: the names are seeded.

**Non-Goals:**

- Closest-spelling matching (`Treziguet` ↔ `Trezeguet`, `Ko Seulki` ↔ `Go Seul-Ki`): those rows link articles whose items rarely carry the squad file's spelling, and a spelling rule is a separate decision.
- Names for coaches, line-up rows or box scorers.

## Decisions

### D1. Shirt number and a name of the item, strength 1

`match_strength` takes the names of the row's item. When the rules so far give 0, an equal shirt number with a name word shared between the entry's name and any of the item's names scores 1, as an equal shirt with a shared word in the row's own name does. Words are folded as now (accents, case, punctuation), so `Léo Silva` and `Leo Silva` are the same words. A row without a linked article, or whose item has no names, scores as before.

The shirt number is required, as it is for a shared word in the row's name. A name word alone isn't enough: squads hold several `Mohamed`s.

*Alternative considered:* a shirt number alone where the article gives no dates of birth. 2000 Al-Nassr has two players with each other's numbers in the two sources, and Corinthians' `Nene` (15) would take Wikipedia's `Yamada` (15); both are wrong.

### D2. A seed of item names

`seeds/wikidata_names.yaml` holds one line per item, `Q1530829: ["Hugo Leonardo Silva Serejo", "Leo Silva", "Léo Silva"]`, sorted by QID. The list is the item's labels and aliases in every language, without duplicates, keeping only names with a Latin letter: a name in another script can't share a word with a squad file's name. Like the title seed, it loads line by line without a YAML parser. An item it lacks has no names.

Only items that could need the rule go in: rows the tool (D4) finds with a linked article and the shirt number of an entry left unmatched. On the deployed data that's 52 items, not the ~40,000 the squads articles link.

*Alternative considered:* asking Wikidata at sync time. That brings back the live lookups pinned-wikipedia-qids removed, and a renamed alias would change a pinned season.

### D3. The names are part of the skip check

`with_titles` also folds in the seed's names for the items the season's linked titles resolve to. A new seed entry re-syncs only the seasons that link that item, as a corrected QID does.

### D4. `just wikidata-names` fills the seed from a local sync

The tool reads every pinned squads article from the revision cache, and the squad entries of its season from the database a local sync wrote (`DATABASE_URL`). For each section it finds the team as the sync does (`section_team`), matches rows with today's rules, and collects the items of rows with a linked article and the shirt number of an entry still unmatched. It asks Wikidata (`wbgetentities`, 50 ids per request, a pause between requests) for those the seed lacks, adds them, and never changes an entry already there. It prints how many it added. An item Wikidata no longer has is written with an empty list, so the tool doesn't ask again.

*Alternative considered:* run the tool inside the sync. The sync would then depend on Wikidata again (D2).

## Risks / Trade-offs

- [A wrong alias on Wikidata pairs the wrong players] → it also needs the same shirt number in both sources, within one team-season. The 27 pairs it adds on the deployed data were checked by hand: all are the same players.
- [The seed only covers seasons synced locally before the tool runs] → a missing item only leaves an entry unannotated, as today; the tool is rerun when squads articles are pinned, like `just wikipedia-qids`.
- [Code change makes the next nightly a full run] → expected; it runs in about two hours, well within the 4 h deadline.

## Migration Plan

None: the sync rewrites the annotations of the seasons it re-syncs. After the deploy, `FIFA Club World Cup 2018: MISMATCH goals Kashima Antlers v CD Guadalajara` turns `GONE` and comes out of the infra repo's `known-mismatches.txt`.
