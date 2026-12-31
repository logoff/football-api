# Design

## Context

A box season (`wikipedia_layout: boxes`) reads a local Wikipedia's match boxes, labels rounds from headings, checks ties by date, and takes from English pages only the rounds the local pages lack (`copa-del-rey-from-spanish-wikipedia` D3). In a French page, a round with a club the season can't name is left out with the rounds before it (`coupe-de-france-from-french-wikipedia` D2).

Portuguese Wikipedia's Taça articles box every match from the first round from 2019-20; earlier seasons box only the final, 2018-19 only rounds 1, 2 and the final, and 2011-12 lists its clubs in boxes under "Equipas Participantes".

## Goals / Non-Goals

**Goals:** the Taça seasons whose Portuguese boxes add rounds, dates or scorers read from them, as far back as their rounds can be checked.

**Non-Goals:** 2018-19, whose Portuguese boxes skip rounds 3 to the semi-finals; the seasons before, whose pages box only the final; identities for clubs with no article and no item.

## Decisions

### D1. Portuguese boxes

`parse_portuguese_boxes` reads every `{{Footballbox collapsible}}` and `{{Footballbox}}` from the page's `data-mw`. The first uses English parameters (`team1`, `score`, `date`, `goals1`, `aet`, `penaltyscore`), the second Portuguese ones (`time1`, `placar`, `data`, `gols1`, `prorrogação`); the reader takes either. Clubs are the first link in each team cell, with a division in brackets (`(CP)`, `(3)`) dropped from the shown name before or after it; an interlanguage link (`{{ill|en|Title|…|Shown}}`) names another Wikipedia's article, so its club is one without a link here, named by its last argument. Dates are `{{Start date|2019|09|08}}` (also `10 {{Start date|2021|2||}}`, the day before it), `8 de setembro de 2019`, `8 Setembro 2019` or English months. `Walkover` or `w/o` is no match, and a box with neither club nor score is a placeholder. Headings map to English rounds (`portuguese_round_label`): numbered rounds in Arabic or Roman numerals, `Dezasseis-avos-de-final`, `Oitavos`, `Quartos`, `Meias-Finais`, `Final`; a box's `round` (`Serie A`) names a round only when it is one.

The round of 16 is `Round of 16`, as openfootball's 2024-25 names it, where English Wikipedia's tables call it the fifth round.

### D2. Rounds with a club without a link

The rule of `coupe-de-france-from-french-wikipedia` D2 applies to Portuguese pages too: a round with a club the season can't name is left out with every earlier round of the local pages, and a box without a result is left out. Unlinked clubs with an item are mapped per season: an exact match on a Portuguese football club's Wikidata label, a club whose label contains the shown name and nothing else plausible, or the item of the article an interlanguage link names.

### D3. The seasons

The Portuguese page is each season's first pin. The Taça draws round 1 losers back in for round 2 (repescagem): those the season's boxes show losing round 1 and playing round 2 are listed in `wikipedia_readmitted` (21 in 2019-20, as its article says). Red links get the treatment of the French ones: on the club's entry when a Portuguese club's label matches the title exactly, else an entry of their own named by the `[pt]` title. Two source errors leave out rounds (`wikipedia_skip`): in 2020-21 round 1, the box for Lusitano de Évora v Moncarapachense gives the shoot-out to one club and bolds the other, and both play on; in 2022-23 round 2, the article links Vasco da Gama of Ponta Delgada to the Vidigueira club's article. In 2020-21 a round 3 box links today's Estrela da Amadora where the other rounds link the club openfootball uses; the season maps it back. Where both Wikipedias date a match, all 729 scores agree.
