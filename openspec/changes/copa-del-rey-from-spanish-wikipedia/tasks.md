# Tasks

## 1. Reader

- [x] 1.1 `parse_spanish_boxes` and the Spanish rounds; `ItalianBox` becomes `CupBox` (D1)
- [x] 1.2 English pins give only the rounds the local pages lack (D3)
- [x] 1.3 Tests

## 2. Teams named by a Wikipedia title

- [ ] 2.1 `wikipedia` keys in `TeamSeed`, checked against the title seed at load (D2)
- [ ] 2.2 The sync stores the keys as `wikipedia` refs and matches entries by them; `resolve_side` reads non-QID identities as keys
- [ ] 2.3 The box reader and the verification resolve a title without an item through the keys
- [ ] 2.4 Tests

## 3. Seasons

- [ ] 3.1 Pin the editions whose ties check on `es` (35 of the 43), with their rounds and per-season fixes (D4); fill the title seed
- [ ] 3.2 Look up each of the 87 titles without an item on Wikidata; put the ones with an item on its club's entry, give the rest entries of their own
- [ ] 3.3 Sync the Copa del Rey locally and compare with English Wikipedia's matches
- [ ] 3.4 README and the catalog docs

## 4. Archive

- [ ] 4.1 Archive the change
