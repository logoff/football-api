# Tasks

## 1. Reader

- [x] 1.1 `parse_spanish_boxes` and the Spanish rounds; `ItalianBox` becomes `CupBox` (D1)
- [x] 1.2 English pins give only the rounds the local pages lack (D3)
- [x] 1.3 Tests

## 2. Teams named by a Wikipedia title

- [x] 2.1 `wikipedia` keys in `TeamSeed`, checked against the title seed at load (D2)
- [x] 2.2 The sync stores the keys as `wikipedia` refs and matches entries by them; `resolve_side` reads non-QID identities as keys
- [x] 2.3 The box reader and the verification resolve a title without an item through the keys
- [x] 2.4 Tests

## 3. Seasons

- [x] 3.1 Pin the editions whose ties check on `es` (35 of the 43), with their rounds and per-season fixes (D4); fill the title seed
- [x] 3.2 Look up each of the 87 titles without an item on Wikidata; put the ones with an item on its club's entry, give the rest entries of their own
- [x] 3.3 Sync the Copa del Rey locally and compare with English Wikipedia's matches
- [x] 3.4 README and the catalog docs

## 4. Archive

- [x] 4.1 Archive the change
