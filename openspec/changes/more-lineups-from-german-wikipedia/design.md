## Context

lineups-from-german-wikipedia reads `{{Fußball Gruppenspiel}}` templates from pinned German pages (`lineups_wikipedia`). It pairs each template with a match by its starters' membership of the two teams' squads (D3) and links each player to a squad entry by the article's Wikidata item, then by name (D4).

AFCON seasons have squads from Wikipedia (afcon-squads), so their templates pair as the Euro's do. Club competitions (Champions League, Europa League, Cup Winners' Cup, Conference League, UEFA Super Cup, Libertadores, Sudamericana) have no squads. Their German season articles hold one template, the final's, with each club's article in `HEIM NAME` and `GAST NAME` (`[[Tottenham Hotspur]]`, `'''[[FC Liverpool]]'''`). Every seeded team has a Wikidata item, and a box's clubs already resolve to teams by that item through the title seed and `reference_wikidata` (wikipedia_season `team_qids`).

## Goals / Non-Goals

**Goals:** line-ups, substitutions and cards for AFCON 2008–2025 and for the club finals German Wikipedia gives; players of those finals linked to the people other seasons know.

**Non-Goals:** club matches before the final; templates other than `{{Fußball Gruppenspiel}}`; changes to the events check, which already covers Wikipedia seasons with German line-ups (lineups-from-german-wikipedia D8).

## Decisions

### D1. AFCON pins its pages

AFCON 2008–2025 pin their pages with `just lineup-pages Q83145 --write`, as the Euro did. No code changes for them.

### D2. A template pairs by its clubs first

The parser keeps each side's `NAME` link target (`TemplateSide.team`: the article, or null without a link, as with a flag template `{{FRA}}`). The title seed must hold these articles too, so `just wikipedia-qids` adds the team articles that the pinned Euro and Copa América pages already link. A template whose two articles resolve, through the title seed, to items that are the home and away teams of a played match within a day of its date pairs with that match, in either orientation. The team items accept a seeded team's `reference_wikidata` as its own, as the boxes do. Only when no match pairs by club does the template try the squad pairing (lineups-from-german-wikipedia D3). Two matches fitting by club (a replay on the next day) pair neither.

*Alternative:* pair finals by date alone. Rejected: a two-legged final and a third-place match share their dates with other matches in some seasons, and the club check costs nothing.

### D3. A season without squads takes them from its templates

A season with `lineups_wikipedia` and no `squads` reads and pairs its templates before its squads. Each paired side's starters and substitutes who came on become the squad entries of that team: the listed name is the name the template writes, the Wikipedia name is the article's title without a trailing disambiguation, and the QID is the article's item. Card names are surnames and add no entries. Two players of one side with one written name take their article titles instead. The identity pass joins each entry to the person holding the same item (wikipedia-squads-and-coaches). Templates pair by teams first, and the players of those templates then let the season's other templates pair by their starters, by item or by name (D3 of lineups-from-german-wikipedia), as a club's page of its whole campaign needs: its group matches name the opponent without a link. Squads are synced before matches are stored, so this pairing runs against the season's parsed matches; the events step pairs again against the stored matches, by the same clubs and days. A club's entries have no nationality: the template doesn't give one, and the club's country would be wrong for its foreign players.

The season's `players` coverage is `appeared`, as with squads from line-ups (club-squads-from-lineups D5): its team-seasons list the players who appeared in the matches it stores line-ups for.

*Alternative:* link the template's players to people by item, without squad entries, as box scorers are (link-box-scorers-by-qid). Rejected: it needs item columns on line-up, substitution and card rows and a new pass in the identity code, where squad entries already do it.

### D4. The tool skips qualification pages

`just lineup-pages` leaves out a sub-page whose title has a `/Qualifikation` segment (`Afrika-Cup 2022/Qualifikation/Erste Runde`). Its templates belong to qualifiers, which the season doesn't hold.

## Risks / Trade-offs

- [A club article in the template is a redirect or a disambiguation] → the title seed resolves redirects. A title without an item leaves the template to the squad pairing, which a season without squads can't do, so the template is logged as unpaired.
- \[`appeared` for a season whose line-ups are `partial`\] → the coverage values together say it: only the final's players are listed.
- [A player of a final has no German article] → the entry keeps the written name and has no item. The identity pass treats it as it treats any squad entry without an item.

## Integration

Local sync with verification of AFCON and the seven club competitions, after `just lineup-pages --write` and `just wikipedia-qids` (5,301 titles added, 1,574 without an item):

- **AFCON:** 19 seasons pinned (2006–2025, and the finals of 1957–2004 that the German articles hold), 193 matches filled: 5,458 line-up entries, 1,212 substitutions, 635 cards, 51 entries unlinked. 2010 and 2012 are full; 2013 and 2015–2025 give only some matches or the final. German Wikipedia dates all six 2008 Group B templates 21 January and 2006's Cameroon v Togo the 21st, so those don't pair. Events check: 80 of 137 compared agree (58%), the rest mostly minutes two to five apart and spellings (`El-Saka`, `El-Saqqa`).
- **Clubs:** 233 seasons pinned, 297 matches filled: 7,706 line-up entries, 1,129 substitutions, 624 cards, none unlinked. Squads from templates: 6,290 entries, 5,417 with an item (Super Cup 99%, Champions League 95%, Europa League 89%, Cup Winners' Cup 77%, Libertadores 70%, Sudamericana 45%). Each Super Cup season pins `Liste der UEFA-Super-Cup-Spiele` and pairs its one match. Events check: 64 of 91 compared agree (Super Cup, Libertadores, Sudamericana); the other finals have no English line-up table pinned (UNCONFIRMED).
- **Found while integrating:** a club's campaign page (`UEFA Champions League 1998/99/Manchester United`) names group opponents without links, so its templates paired only in the events step, by starters, leaving players who missed the final without a squad entry. The squads step now pairs those too (D3), first by item, then by name, which linked the last 185 entries.
