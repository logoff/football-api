# Proposal

## Why

The World Cup and Club World Cup squad files that openfootball publishes strip accents and write names in a few house styles (`Lothar Matthaeus`, `Kim Teaho`, `Neuer Manuel`). Person identity (players-as-persons) groups squad entries by folded name and date of birth. Spellings that fold differently (Mueller/Müller, reversed name order), or entries without a date of birth, leave one person split over several players. And no player has a stable external identifier: Wikidata QIDs were a non-goal of players-as-persons because no source gave them. Coaches were left for later for the same reason. openfootball has no coach lines.

English Wikipedia has a "squads" article for every season we hold squads for: `<year> FIFA World Cup squads`, `<year> FIFA Club World Cup squads` (`… Club World Championship …` for 2000 and 2005), `UEFA Euro 2020/2024 squads` and `2021/2024 Copa América squads`. Every team section lists shirt number, position, the player linked to their article, the date of birth (national teams), and a head-coach line linked to the coach's article.

A spike on 2026-12-15 read all 48 articles and matched them against the synced database:

- **Every team section matched a team, and 99% of squad entries matched a row.** Rows were matched by shirt number, date of birth and folded name: World Cup 12,089 of 12,204, Club World Cup 4,090 of 4,148, Euro 1,245 of 1,245, Copa América 687 of 690.
- **Names.** About 3,900 entries get their accents or case back. About 2,400 get a better spelling: Matthäus, Predrag Đajić, Münzenberg, Kim Tae-ho, Micah Lea'alafa, Hamoud Al-Shemmari.
- **Dates of birth.** Every Euro and Copa América entry gets one (the squad files give only the year). 521 entries have a date that differs from Wikipedia's, mostly in the 1930–1962 World Cups, where the source's dates look approximate (several are 1 January).
- **QIDs.** Almost every matched row links an article: 12,147 distinct QIDs once redirects are resolved. Against today's identity pass, 104 QIDs are split over two or more players (108 extra records: Manuel Neuer, Thomas Müller ×3, Neymar, Choupo-Moting…). One player holds two QIDs: two Swedish Jan Olssons (born 1942 and 1944) merged because the source gives the 1974 one the other's date of birth.
- **Coaches.** 794 coach entries over 742 team sections, all linked. 145 of the coaches are also players in our data (as players-as-persons expected: Zagallo, Beckenbauer, Deschamps…).

## What Changes

- **A Wikipedia squads source per season.** A season with squads can name its squads article, pinned to a revision like `wikipedia_source`. The sync reads its team sections, matches each section to one of the season's teams and each row to one of that team's squad entries, and stores what the row says on the entry: the name as Wikipedia writes it, the date of birth and the player's QID. The squad file stays the source of squad membership. Wikipedia only annotates the entries.
- **QIDs drive identity.** Entries with the same player QID are one person. Entries with different QIDs are never the same person. Entries without a QID keep today's rule, using Wikipedia's date of birth where the entry has one. `seeds/players.yaml` overrides still win.
- **Wikipedia's date of birth wins.** A person's date of birth and birth year come from Wikipedia when any of their entries has one. Each squad entry keeps the date its squad file gives, and Wikipedia's next to it.
- **Display names from Wikipedia.** A person's `display_name` is the Wikipedia spelling of their most recent linked entry. Without one, today's rule applies. `listed_name` stays as the squad file writes it, so goals and events keep resolving against it.
- **Players carry their QID.** A person with a QID has `external_ref(wikidata, Q…)`, and the API shows it as `wikidata_id`.
- **Coaches.** A new coaching role: one entry per coach per team-season, with the name as the article writes it, a role (`HEAD_COACH`, or `CARETAKER` where the article says so) and the coach's QID. Coaches join the same identity pass, so a coach who was a player is the same person with the same UUID. They are matched only by QID. A coach without a linked article is a person of their own.
- **API: coaches.** `GET /v1/coaches` (filters `team_id`, `season_id`, `competition_id`) and `GET /v1/coaches/{id}` list people with coaching entries, each with a `coaching` list (team, season, role, listed name). GraphQL gets `coach(id:)`, `coaches(…)`, `Coach.coaching` and `Season.coaches`, plus `Player.coach` and `Coach.player` for people with both roles.
- **BREAKING: merges and one split.** The first sync merges about 108 players into the people they belong to. Their UUIDs become aliases, as in players-as-persons. It also splits the two Jan Olssons, and the minority one gets a new UUID. `display_name` and `dob` change for several thousand players.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: the Wikipedia squads source and its matching, QID-first identity, coaching entries.
- `catalog`: player names, dates of birth and QIDs from Wikipedia; a coach catalog.
- `graphql-api`: coach queries and links between the player and coach roles.

## Impact

- **Schema:** `player_team_season` gains `wikipedia_name`, `wikipedia_dob` and `wikidata_id`. A new `coach_team_season` table, and an enum for the coaching role.
- **Seeds:** each season with squads gains a pinned `squads.wikipedia` article (48 seasons). The pins tool learns to print it.
- **Code:** a squads-article parser in `ingestion/wikipedia.py`, the row matcher, a cached title → QID resolution per pinned revision, the identity pass (QIDs, coaching entries), REST and GraphQL for coaches, `schema.graphql`.
- **Clients:** about 108 player UUIDs become aliases. Many `display_name` and `dob` values change. One player splits.
- **Docs:** README (sources and licences: Wikipedia squads under CC BY-SA, players, coaches, known gaps).
