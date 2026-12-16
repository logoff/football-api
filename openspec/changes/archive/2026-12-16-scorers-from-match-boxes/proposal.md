# Proposal

## Why

Every season read from Wikipedia comes from match boxes (`Football box`), and the reader takes only each box's date, clubs and score. The boxes also list who scored, and when. That holds for the European Cup and UEFA Cup histories, the Cup Winners' Cup, the super cups, the Intercontinental Cup, the Copa América up to 2019, Euro 1984 and 1992, the Copa Libertadores editions and every Africa Cup of Nations, yet none of those seasons has scorers today. Euro, the Copa América and the AFCON now have squads, so their scorers could link to players.

A spike on 2026-12-16 read the scorer lines of every pinned Wikipedia cup season (1,072 seasons):

- **Markup.** The rendered boxes are regular: a goal icon (`span.fb-goal`) after each scorer's name, then comma-separated minutes, each optionally `(pen.)` or `(o.g.)`. A bare icon is a goal without a minute. A golden or silver goal has its own icon outside `fb-goal`.
- **Coverage.** 644 seasons list as many goals as the score in every played match, 50,105 goals in all. That covers every Champions League, UEFA Cup, super cup and Africa Cup of Nations season read from Wikipedia, and most Copa América and Cup Winners' Cup seasons. Most domestic cup seasons miss scorers, because they come largely from results tables.
- **Forfeits.** Four seasons fall short only because a forfeit's box gives the awarded score without saying so, while listing the goals of the match as played or none at all.
- **Ambiguous names.** Linked by name alone, 1.2% of Copa América goals and 5% of AFCON goals stay unlinked, mostly surnames two squad members share (`Keïta`, `Ouédraogo`). The box links the scorer's article, and squad entries carry the QID of that same article.

## What Changes

- **Reader:** read each box's scorer lines. Each goal has its side, the name as shown, its minute and added minute when given, whether it was a penalty or an own goal, and the linked article. A box's goals count only when there are as many for each side as the score; a goalless draw lists none. When two copies of a match are merged, the scorers come from the first copy that lists them.
- **Coverage:** a season read from Wikipedia keeps its scorers only when every played match that isn't awarded lists them. Otherwise no match keeps any, as scorer coverage is the season's.
- **Linking:** in a season with squads, a goal links first to the side's squad entry with the QID of the scorer's article, then by name as today.
- **Data:**
  - The four forfeits go into `seeds/awarded.yaml`, which also fixes them as `awarded`.
  - The scorer articles the squad seasons link go into `seeds/wikipedia_qids.yaml`.
  - The README coverage table is updated.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `ingestion`: scorers from Wikipedia match boxes.
- `matches`: goal scorer linking by QID, and how scorer coverage is decided.

## Impact

- **Code:**
  - `ingestion/wikipedia.py` (`BoxGoal`, scorer cells, `merge_boxes`).
  - `ingestion/wikipedia_season.py` (goals onto parsed matches, scorer QIDs).
  - `ingestion/openfootball/text_parser.py`: `ParsedGoal` gets an optional name, minute and QID.
  - `sync.py` (completeness after awarded flags, QID linking).
- **Seeds:** `awarded.yaml` (4 entries) and `wikipedia_qids.yaml` (387 titles).
- **Data:** about 50,000 goals in 644 seasons. Squad seasons link 99% of their goals, with 33 of 8,685 unlinked. The full sync grows by these inserts.
- **API:** no schema change. `minute` was already nullable, and so was `scorer_name`, which is now also null for a goal the box lists without a scorer.
