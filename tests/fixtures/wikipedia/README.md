# Wikipedia fixtures

Hand-written HTML that reproduces the *structure* of the rendered results grid of a
league season article (the `sports results` module's table). The values are made up
and no text is copied from Wikipedia.

`cup.html` reproduces the structure of a cup season article's match boxes: the "Football box
collapsible" template (`table.tmpl-football-box-collapsible`) and the "Football box" template
(`div.footballbox`), with every score form the reader handles. Clubs, dates and scores are made up.

`squads.html` reproduces the structure of a "squads" article: national team tables (`No.`, `Pos.`,
`Player`, `Date of birth (age)` with a hidden `bday`), a footnoted header, a red link, a row without
a shirt number, coach lines (two head coaches, a foreign coach after a flag, a caretaker), and a club
squad split into two tables with a `Nation` column. Names, dates and clubs are made up.
