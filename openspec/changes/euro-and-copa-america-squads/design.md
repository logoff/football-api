# Design

## Context

See proposal.md. A season's squads come from openfootball squad files (`squads.style` `more` or `per-team`, and `files`). A pinned `squads.wikipedia` article annotates the entries: each section goes to the team whose entries match most of its rows, and each row gives its entry the Wikipedia name, date of birth and QID (wikipedia-squads-and-coaches). The identity pass then groups every entry into people by QID first, then by name and birth year.

## Goals / Non-Goals

**Goals:** squads, coaches and linked scorers for every Euro and Copa América edition that has no squad files.

**Non-Goals:** line-ups or cards for those editions. Keeping squad files where they exist: 2021 and 2024 keep theirs, and the article still only annotates them.

## Decisions

### D1. A squads style `wikipedia`

`squads: {style: wikipedia, wikipedia: {title, revision}}`, with no `files`. The seed rejects this style without a pin or with files, and the other styles without files. A season sourced from Wikipedia (`wikipedia_source`) accepts squads of this style, since nothing in them comes from openfootball. Each row becomes a squad entry: `listed_name` and `wikipedia_name` are the row's name, the shirt number, position and date of birth (and birth year) are the row's, the nationality is the team's country, and `wikidata_id` is the linked article's QID. Two rows of one squad with one name get the shirt number, as squad files do (squad-file-rows D4). Entries carry an external ref under `wikipedia`, keyed by article, heading and name, so a re-sync finds them.

*Alternative:* generate squad files from the articles. That would be a second copy of the same data, with nothing to say which one is right.

### D2. A heading names its team

Without squad entries to match, a section goes to the season's team its heading names: first through the team's source spellings (`West Germany`), year-scoped as for a squad file's team line, then by the team's name (`CIS`, `Republic of Ireland`). `squads.sections` maps a heading to a team QID (`FR Yugoslavia: Q1131732`, Euro 2000), or to null for a squad the season leaves out (Yugoslavia, Euro 1992; Argentina and Canada, Copa América 2001). A heading that names no team of the season, a team two sections name, or a `sections` key no section has, fails the season.

*Alternative:* add `FR Yugoslavia` as a spelling of Serbia and Montenegro. Spellings are openfootball's, and this one isn't.

### D3. The identity pass is unchanged

Entries from articles go through the same pass. With a QID they join that person: the 1959 Copa América entry linking Pelé's article joins his World Cup entries, whatever the spelling. Without a QID and with a date of birth they follow the name rule. Without either they stay their own person, since the rule can't place them (about 1,000 early Copa América entries).

### D4. Coach lines naming nobody

A coach line whose names, notes aside, are `n/i`, `n/a`, `unknown`, `none`, a dash or `?` gives no coach. Today `n/i` is split at the slash into the coaches `n` and `i`. A name with the word `committee` is not a coach either. No stored coaching entry matches any of these.

## Risks / Trade-offs

- [An article's row is wrong, or two rows link one article] → Rows are read as the pinned revision has them. The identity pass already keeps two entries of one season apart when they share a QID.
- [About 1,000 early Copa América people with neither a QID nor a date of birth] → They stay their own people, so the same player in two early editions can appear twice. `seeds/players.yaml` `same` can join them when someone checks.
- [A full re-sync] → The code change changes the fingerprint, so the next sync on `main` re-reads every season, as any code change does.
