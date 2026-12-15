# Proposal

## Why

Two goals and 25 line-up, substitution and card entries of seasons with squads still link no player. Looking at them showed that the Wikipedia names (wikipedia-squads-and-coaches) would link only three of them, one wrongly. The real cause is the parsing of openfootball's `more` squad files:

- **Rows without a birth date are dropped.** The parser requires `b. YYYY`, so 41 players listed without one (mostly 1930–1958 World Cups: Peru's Alberto Denegri, Egypt's Mostafa Kamel Taha, Cuba's José Rodríguez) have no squad entry, and their line-up names can't link.
- **Position `?` is dropped.** 2 rows (Necaxa's Ignacio Ambriz in 2000, Estudiantes' Federico Fernández in 2009) list it.
- **Managers are stored as players.** Before 1954 a manager's line has no `-,` prefix (`James McREA (SCO), MG, …`), so 63 managers of the 1930–1950 World Cups are squad entries with position `MG` and are served as players. Their coaching is already in the coach catalog, from Wikipedia.
- **One name for two players loses one.** North Korea's 2010 squad lists two `PAK Nam Chol` (#14 DF and #4 MF). Entries are keyed by team, season and listed name, so only one entry is kept, and the line-up name finds the same person twice and stays unlinked.

## What Changes

- **More rows parsed:** a `more` squad row without a birth date, or with position `?`, is a squad entry, with no birth year or no position. A standby row without a shirt number (`, Michael CARRICK, …`, England 2014) still isn't.
- **Managers skipped:** an `MG` row isn't a squad entry. **BREAKING:** the 63 people who were only those entries are removed, so their player UUIDs stop resolving. They are coaches, not players.
- **Duplicate names told apart:** when a squad lists one name for two players, each entry's listed name adds its shirt number: `Pak Nam Chol (4)`. A person's name and the identity rule ignore the suffix.
- **Overrides:** three `names` overrides in `seeds/players.yaml`:
  - `Pak Nam Chol` → `Pak Nam Chol (4)` (the line-ups put him in midfield)
  - `Jose Velazquez` → `Guadalupe Velazquez` (Mexico 1950, José Velázquez in Wikipedia)
  - `Haidar Ali` → `Haidar Mohamed` (Al-Wahda 2010, shirt 23)
- **Seasons without squads:** a season without squads skips its `names` overrides instead of failing.

Measured locally: unlinked goals and events of seasons with squads go from 27 to 2. The two left are `Silva` (Portugal, Euro 2024, several Silvas) and `N.N.` (Palmeiras, Club World Cup 2020).

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `catalog`: a squad entry's position is optional, and the listed name of one of two same-name players carries its shirt number.

## Impact

- **Code:** `ingestion/openfootball/squads.py` (the `more` row pattern), `sync.py` (duplicate names, `names` overrides without squads), and `people.py` (the identity name without the suffix).
- **Seeds:** `seeds/players.yaml` gets three `names` overrides.
- **Data:** World Cups 1930–1958 and Club World Cups 2000, 2009 and 2013 gain 47 entries, the 1930–1950 World Cups lose 63, and North Korea 2010 gains Pak Nam-chol II.
