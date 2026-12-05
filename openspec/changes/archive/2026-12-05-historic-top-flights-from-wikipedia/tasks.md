# Tasks

## 1. Code

- [x] 1.1 `grid_label`: the selected section counts as a wrapper (`First Division / Results` → league), and `Group A`-style headings are groups. Tests.
- [x] 1.2 `read_grid_season` also reads the match boxes of the sections listed in `wikipedia_boxes`, each at its heading's stage. Tests with a 1932–33-shaped page.
- [x] 1.3 `Points.bonus` (`margin`, `points`), counted in tables and head-to-head points. Tests.

## 2. England (Football League First Division)

- [x] 2.1 The competition in `competitions.yaml`. 1888-89 to 1892-93 from openfootball `england/archive`, with `wikipedia:` for verification. 1893-94 to 1991-92 pinned with `wikipedia_grids: [First Division]`.
- [x] 2.2 New clubs in `teams.yaml`, by QID.
- [x] 2.3 Eras (two points for a win, then three from 1981-82; goal average until 1975-76, then goal difference). Run the table check, fix deductions and orders in `standings.yaml` with sources, and list the remaining grid errors.
- [x] 2.4 README coverage and known gaps. Sync, test, PR.

## 3. Bundesliga 1963-64 to 2009-10

- [x] 3.1 Seasons, clubs, eras (two points until 1994-95; goal average until 1969-70) and the table check. README. PR.

## 4. Serie A 1929-30 to 2012-13

- [x] 4.1 Seasons (without 1945-46), clubs, eras, play-offs and deductions (1979-80, 2005-06, …) and the table check. README. PR.

## 5. Division 1 / Ligue 1 1932-33 to 2013-14

- [x] 5.1 Seasons (1932-33 with its final), clubs, eras (including the 1973-76 bonus point) and the table check. README. PR.

## 6. Close

- [x] 6.1 `openspec/config.yaml` context: the leagues' new ranges.
