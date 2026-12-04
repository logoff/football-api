# Design

## Context

See proposal.md for why. Today:

- `resolve_scorer(name, candidates)` (`sync.py`) tries three things: the folded name equal, then `short_name_matches` (surname aligned from the end, with abbreviations), then the name equal ignoring spaces. Goals pass both squads as candidates. Line-ups, substitutions and cards pass their side's squad.
- `fold` (`names.py`) is NFKD with combining marks dropped. Letters with no decomposition (`æ`, `ø`, `ł`, `ß`) become separators, so `Mæhle` folds to `m hle`.
- `events_check.py` (match verification) has `_LETTERS` (the table for those letters), `words`, `_PARTICLES` and `_similarity`, a per-word `SequenceMatcher` average with threshold `SIMILAR = 0.7`. With them it pairs line-up names with Wikipedia's.
- `people.py` groups squad entries by `fold(name)`.

## Goals / Non-Goals

**Goals:**

- One resolver, used by goals and all three event kinds. It never guesses between two squad members.
- Resolution and verification share one notion of "alike names".

**Non-Goals:**

- Accents for players only in accent-stripped sources (a separate change, from Wikipedia's squad articles).
- Using shirt numbers or line-ups to resolve goals. Goals carry no numbers, and only some seasons have line-ups. `names` overrides cover what's left.

## Decisions

### 1. Shared name helpers in `names.py`

`_LETTERS`, `_UMLAUTS`, `words`, `_PARTICLES`, `similarity` and `SIMILAR` move from `events_check.py` to `ingestion/openfootball/names.py`, and `events_check.py` imports them. `fold` applies `_LETTERS` before NFKD, so its output for every other name stays the same. `people.py` keeps calling `fold`, so `Mæhle` and `Maehle` now share a key.

*Alternative:* a second fold just for resolution. Two keys for "the same name" would drift apart, and identity would keep the `æ` bug.

### 2. The resolver

```python
def resolve_player[P](name: str, squad: Sequence[tuple[P, str]], overrides: Mapping[str, P]) -> P | None
```

The steps run in order, and each looks for exactly one match:

1. **Override:** `overrides[fold(name)]`.
1. **Equal:** `fold(name) == fold(listed)`, or equal with spaces removed. The two used to be separate steps. Merging them makes no difference, since a tie in either one stops resolution.
1. **Surname:** `short_name_matches(name, listed)`.
1. **Same words:** `sorted(words(name)) == sorted(words(listed))`.
1. **Given name:** `name` is one word and equals `words(listed)[0]`, with `listed` having two or more words.
1. **Close spelling:** `similarity(name, listed) >= SIMILAR`, and the best score leads the second best by at least `0.1`.

A step that finds more than one candidate returns None at once, as today, so a later and looser step never overrides an ambiguity. *Example:* `Silva` matches two surnames at step 3 and stays unresolved. Step 6 can't pick one Silva.

The `0.1` margin is a new constant, `CLEAR_LEAD`. Verification instead requires each name to be the other's best match, and it pairs whole line-ups. A scorer is one name against a squad, so a lead over the runner-up is the natural equivalent. On the local data it resolved 79 distinct spellings this way, and all of them were reviewed. Two looked doubtful but are right. `Gabriel Correa` → `Carlos Correa` is Uruguay 1990's No. 15, whom the squad file misnames. `Hamadi Agrebi` → `Agrebi Ben Rehaiem` works because Wikipedia links Agrebi to Mohamed Ben Rehaiem. It also resolved `Carlos Tenorio` → `Tenorio` and `Hamdou Elhouni` → `Hamdou Mohamed`, which the proposal expected to need overrides. Both are right. `Marc Degryse` → `Marc De Grijse` (0.81 against 0.73) misses the lead, because the two candidates share the given name, so it gets an override.

### 3. Candidates: one side

- **Goals:** the squad of `side`'s team, or of the other team when `is_own_goal`. That's `sync_goals` with `ctx.squads[team]`.
- **Events:** their side's squad, as today.

If the scoring side's squad is empty (a season without squads), the goal stays unresolved, as today.

### 4. `names` overrides

```yaml
names:
  - competition: Q19317
    season: "1990"
    team: Q166776 # Belgium
    name: "Marc Degryse"
    entry: "Marc De Grijse"
    source: https://en.wikipedia.org/wiki/Marc_Degryse
```

The seed model is `NameOverride(EntryRef + entry: str, source)`. At sync time `SeasonContext` gets `names: dict[team_id, dict[fold(name), person_id]]`, built after `sync_squads` from the overrides of that competition and season. `entry` has to be a listed name of that team-season, or the season fails, naming the override. The check runs in the season's own transaction, so a bad override costs only that season. `PlayerSeeds.check` checks QIDs and seasons like the other overrides. A season's overrides are part of its sync fingerprint, like its `awarded.yaml` entries, so editing one re-syncs that season.

### 5. What a resolved name stores

As today, a resolved goal has `scorer_player_id` set and `scorer_name` null, and the API shows the person's `display_name`. Events keep `player_name` (the source spelling) and set the reference.

## Risks / Trade-offs

- [Step 5 (given name) joins a different player who shares a first name with the real scorer, when the real one isn't in the squad file] → It only fires on a single-word name, and only when exactly one squad member starts with that word. Squad files list the whole squad, so the real scorer is there. The data check below lists every step-5 and step-6 resolution for review.
- [Step 6 accepts a wrong close spelling] → `SIMILAR` plus a clear lead. Every step-6 resolution is logged at debug level, and the local run's list goes in the PR.
- [Line-up resolution changes for events verification] → It pairs stored names with Wikipedia's independently, so more links don't change its results. Its tests guard this.

## Migration Plan

None. The next sync is a full one (code changed), and it re-resolves every goal and event.
