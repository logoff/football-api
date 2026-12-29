## MODIFIED Requirements

### Requirement: Substitutions

The system SHALL store each substitution with its side, minute, the player going off and the player coming on, including substitutions of players who themselves came on as substitutes. A substitution SHALL be stored only when its source says who replaced whom, or when a German template gives only minutes and it is the side's only change at that minute. A match with a change that can't be paired that way SHALL store no substitutions, while its line-ups still list every player who came on.

#### Scenario: Chained substitution

- **GIVEN** the fragment `EMAM ASHOUR (14' ZIZO (79' MOHAMED AFSHA))`
- **WHEN** the match is ingested
- **THEN** there is a substitution at minute 14 with `Emam Ashour` off and `Zizo` on
- **AND** a substitution at minute 79 with `Zizo` off and `Mohamed Afsha` on

#### Scenario: Chain in a German template

- **GIVEN** the template fragment `[[Nelson Valdez]] (74. [[Roque Santa Cruz]], 81. [[Oswaldo Martínez]])`
- **WHEN** the match is ingested
- **THEN** there is a substitution at minute 74 with `Nelson Valdez` off and `Roque Santa Cruz` on
- **AND** a substitution at minute 81 with `Roque Santa Cruz` off and `Oswaldo Martínez` on

#### Scenario: Minutes only, one change at the minute

- **GIVEN** a template whose home starter `Gustavo Neffa` has `{{Auswechslung|75}}` and whose home reserve `Eumelio Palacios` has `{{Einwechslung|75}}`, with no other home change at 75
- **WHEN** the match is ingested
- **THEN** there is a substitution at minute 75 with `Gustavo Neffa` off and `Eumelio Palacios` on

#### Scenario: Minutes only, two changes at one minute

- **GIVEN** a template in which two home starters have `{{Auswechslung|82}}` and two home reserves `{{Einwechslung|82}}`
- **WHEN** the match is ingested
- **THEN** the match stores no substitutions
- **AND** both reserves appear in its line-up as `SUBSTITUTE`

#### Scenario: Minute written as a template in the bracket

- **GIVEN** the template fragment `[[Édouard Mendy]] ({{Einwechslung|119}} [[Kepa (Fußballspieler)|Kepa]])`
- **WHEN** the match is ingested
- **THEN** there is a substitution at minute 119 with `Édouard Mendy` off and `Kepa` on
