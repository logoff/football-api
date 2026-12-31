# Design

## Context

A box season (`wikipedia_layout: boxes`) reads a local Wikipedia's match boxes, labels rounds from headings, checks ties by date, and takes from English pages only the rounds the local pages lack (`copa-del-rey-from-spanish-wikipedia` D3). A club is the article a box links, through the title seed's item or a team's title key; a club shown without a link needs the season's `wikipedia_qids`, or the season fails.

French Wikipedia's Coupe de France articles use `{{Feuille de match}}` in 1917-18 to 1923-24, 1928-29, 1929-30, 2000-01, 2001-02 and from 2008-09; most others give results tables, which this change doesn't read.

## Goals / Non-Goals

**Goals:** every Coupe de France season whose French boxes add matches, dates or scorers read from them; the early rounds kept as far as their clubs can be named.

**Non-Goals:** French results tables (undated two-legged rows, a later change); identities for clubs with no article and no item; 2008-09 to 2010-11, whose boxes give only rounds 7, 8 and the final, and 2024-25, which openfootball gives.

## Decisions

### D1. French boxes

`parse_french_boxes` reads every `{{Feuille de match}}` from the page's `data-mw`, like the Spanish reader: the first link in `équipe 1`/`équipe 2` for the clubs, after which a cell may link the club's division (`(L2)`, dropped from the name it shows); `score` with `{{ap}}` or `a.p.` for extra time and `score tab` or `t.a.b.` for a shoot-out; `date` in its French forms (`Dimanche 18 septembre 1921`, `{{date|3|janvier|2020}}`, `{{Date|03/01/2020}}`, a day and month alone); `buts 1`/`buts 2` with `{{but|53|pen}}`, `{{but|12||40}}` and `csc` for scorers. A `Forfait` without a score is a walkover, not a match; `Tapis vert (2 - 1)` is the awarded match with the score on the pitch; `Annulé` or a struck score is no match. Headings map to English rounds (`french_round_label`: `Septième tour` → `Round 7`, `Seizièmes de finale` → `Round of 32`, `6e tour (seizièmes de finale)` takes its name), a box's `titre` names its round where the headings don't, and regional wrappers (`Métropole`, `Outre-Mer`, `Zone Nord`) say nothing. There is no stage for a round of 64, so each season names it as its numbered round in `rounds` (`Trente-deuxièmes de finale: Round 9`), as the English seasons do.

### D2. Rounds with a club without a link

In a French page, a box showing a club without a link that `wikipedia_qids` doesn't give puts its round in a set instead of failing the season; that round and every earlier one of the local pages are left out, and English pages may fill them as any missing round. Leaving out a whole prefix keeps the tie check sound: every kept tie's winner plays on in a kept round. A box the page gives no result for (`?`, blank) is left out with a warning. The rule is French only: the Italian and Spanish seasons name every club and keep failing on one they can't.

Alternatives: failing the season (today) loses every French season before 2018-19; keying unlinked names as teams would make a team of each spelling a page shows; leaving out single boxes would break the tie check.

### D3. The seasons

The French page is each season's first pin, before its English ones. Clubs a kept round shows without a link are looked up on Wikidata by name; an exact match on a French football club goes in the season's `wikipedia_qids`. Red links get the treatment of `copa-del-rey-from-spanish-wikipedia` D2: on the club's entry when a French club's label matches the title exactly, else an entry of their own named by the title (`[fr]` for the French pages, bare for the English ones). The 2010s articles show only the professional clubs' ties of rounds 5 and 6, whose winners play rounds the page doesn't show; those rounds are skipped (`wikipedia_skip`), as is 2022-23's round 7, which lacks a tie's next match. In 2021-22 Paris FC won round 8 and were thrown out after an abandoned round of 64 match: `wikipedia_eliminated` lists them, and `check_ties` passes a tie neither of whose clubs plays again when one of them is listed.

1922-23 dates a quarter-final after the semi-final and lacks a replay, and 2001-02's boxes have no dates; both stay on English Wikipedia or, for 1922-23, out. Where both Wikipedias date a match, all 749 scores agree.
