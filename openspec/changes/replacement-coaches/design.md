# Design

## Context

See proposal.md. `_coaches` reads the first coach line of a section, splits it into names on `and`, `,`, `&` and `/` after removing everything in parentheses, and links each name to an article in the line.

## Decisions

### D1. A replacement named in a note is a caretaker

`replaced by <name> [for …]` inside a coach's note adds `<name>`, linked like any coach, with role `CARETAKER`, after the coach it replaced. It took charge for the remaining matches without being appointed head coach for the tournament, which is what `CARETAKER` means.

*Alternative:* `HEAD_COACH`. That would show two head coaches in the same way as joint coaches (Argentina 1930), and it would lose the order of events.

### D2. Notes are read before they are removed

Names are split only on separators outside parentheses. Each name's notes are then read for `interim` or `caretaker` (role `CARETAKER`) and for D1, and removed from the name.

## Risks / Trade-offs

- \[Other wordings, such as `sacked`, `succeeded by`\] → None of the 48 pinned articles uses one. A new pin is diffed with `just wikipedia-pins --squads` before it lands.
