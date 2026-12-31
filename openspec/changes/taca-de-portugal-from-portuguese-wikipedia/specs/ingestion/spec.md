## ADDED Requirements

### Requirement: Portuguese cup boxes

A cup season with `wikipedia_layout: boxes` SHALL read its Portuguese Wikipedia pages' `{{Footballbox collapsible}}` and `{{Footballbox}}`, with English or Portuguese parameters: the date, each club the first link of its team cell, else the name it shows without a division in brackets, the score with extra time and shoot-out, and the scorers when they add up to the score. A walkover SHALL be no match.

#### Scenario: A box with Portuguese parameters

- **GIVEN** a `{{Footballbox}}` whose `time1` links `Académico de Viseu FC`, `time2` links `FC Porto`, `data` is `{{Start date|2020|2|4}}` and `placar` `1–1`
- **WHEN** it is read
- **THEN** it is Académico de Viseu 1–1 FC Porto on 4 February 2020

#### Scenario: An interlanguage link

- **GIVEN** a box whose `team1` is `{{ill|en|Lusitano Futebol Clube de Vildemoinhos|Lusitano FCV|Lusitano Vildemoinhos}}`
- **WHEN** it is read
- **THEN** its home club is `Lusitano Vildemoinhos`, shown without a link

### Requirement: Portuguese cup rounds

A Portuguese cup box's round SHALL come from its section headings read as English rounds: `N.ª Eliminatória` and its Roman form as `Round N`, `Oitavos-de-Final` as the round of 16, `Quartos`, `Meias-Finais` and `Final` by name, legs and wrappers skipped. A box's `round` SHALL name its round only when it is one.

#### Scenario: Rounds by number and by name

- **GIVEN** boxes under `3.ª Eliminatória`, `III Eliminatória` and `Oitavos-de-Final`
- **WHEN** they are read
- **THEN** they are in Round 3, Round 3 and the round of 16

## MODIFIED Requirements

### Requirement: French rounds with a club without a link

In a box season, a French or Portuguese page's box showing a club without a link that the season's `wikipedia_qids` doesn't give SHALL leave out its round and every earlier round of the season's local pages; English pages MAY give those rounds as any round the local pages lack. A French or Portuguese box the page gives no result for SHALL be left out. Italian and Spanish pages SHALL keep failing the season on a club they can't name.

#### Scenario: An amateur club in the seventh round

- **GIVEN** a French page boxing rounds 6 to 8 and the final, whose seventh round shows `Jura Dole` without a link
- **WHEN** the season is read
- **THEN** it holds round 8 and the final, and rounds 6 and 7 are left out

#### Scenario: An amateur club in the Taça's first round

- **GIVEN** the Taça de Portugal 2021-22, whose Portuguese page shows `Machico` without a link in round 1
- **WHEN** the season is read
- **THEN** it holds round 2 and every later round, and round 1 is left out
