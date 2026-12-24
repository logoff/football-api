## Context

Events link to people through the season's squad (match-events: Event player resolution), and the identity pass builds people from squad entries, grouping by Wikidata QID first (players-as-persons, wikipedia-squads-and-coaches). League seasons have no squad files, so their events and goals stay unlinked; the scorer-name pass (link-scorers-by-name) only covers goals.

Two sources were tried for the clubs' players:

- Wikidata club membership (P54), through the search API: about 10,800 candidates for 96 clubs, but many current spells are missing (Marcos Senesi has none at Bournemouth); it matched 1,027 of 2,262 names.
- English Wikipedia club season articles: player links in their squad and statistics sections matched 1,852 of 2,142 names of the 73 clubs with such sections, 91% of their line-up entries. 15 clubs have no article under the expected title and 8 have no such section.

## Goals / Non-Goals

**Goals:** every 2025-26 big-five line-up, substitution, card and goal linked to the right person, with Wikipedia's spelling, where the data can tell; nothing linked on a guess.

**Non-Goals:** registered squads (players who never appeared); dates of birth, positions and shirt numbers from the articles (their tables differ by club); older league seasons, which have no line-ups; checking appearances and goals against the articles' tables (accuracy plan item 3).

## Decisions

### D1. Squad entries from the events file

With squads style `lineups`, the season's events file gives each club's squad: every distinct player its line-ups (starters and substitutes who came on), substitutions and cards name, in the events file's spelling (`event_name`). There are no squad files. `players` coverage is `appeared`.

### D2. Club season articles, pinned

`squads.clubs` maps a team's name to a pinned Wikipedia page, as other pins are (the revision is fixed, its HTML cached). `just club-season-pins <competition QID> <label>` writes them: the team's QID → its English article (sitelink) → `<label with en dash> <article> season`, at its latest revision; teams without one are left out and printed.

### D3. Links of squad and statistics sections annotate entries

Of the pinned HTML, the sections whose heading names squad, players, statistics, appearances or goalscorers, and not transfers, loans, staff, kit, awards or discipline, give the candidates: every link to an article, with its text. An entry matches a candidate whose title (without a parenthesised qualifier) or text is the entry's name by `fold`, or with umlauts written out, else by `short_name_matches`. An entry matching exactly one candidate's title is annotated with that title, without its qualifier, as its Wikipedia name, and the title's QID from the title map (pinned-wikipedia-qids). Several → no annotation. Leftover entries are logged.

Taking links rather than reading each table format covers the clubs whose tables differ (`Extended football squad player`, `Fs player`, plain wikitables). The section filter keeps opponents of match boxes out.

### D4. Known people for entries left over

An entry left without a QID takes the QID of the one person with a QID that the scorer-name steps find for its name, club and year (a person known at the club within 10 years, else anywhere for names of two or more words). This links clubs without an article, and names the article spells differently (`Francisco Evanilson de Lima Barbosa`).

### D5. Coverage `appeared`

`players` coverage becomes its own enum (`full`, `appeared`, `none`): `appeared` says the list is who played. A migration moves the column off the shared `coverage` type.

### D6. A player who moves club mid-season is one person

A person holds one squad per season (players-as-persons D2), so a January transfer within the league (Antoine Semenyo, Bournemouth then Manchester City) split them in two. In seasons whose squads come from line-ups, a person may hold one entry per team-season instead: the identity pass compares (season, team) there and seasons elsewhere, and the unique constraint on squad entries becomes (person, team, season). When entries move to another person, events follow by season and team, so a player's two clubs of one season stay apart.

## Risks / Trade-offs

- A wrong link from D3 (two players of one name at a club, one linked): only a single candidate is taken, and the section filter limits candidates to the club's players.
- About 90 pins to keep: the command refreshes them; a pin is only replaced on purpose.
- Articles change during the season; a pinned revision doesn't follow until re-pinned.
