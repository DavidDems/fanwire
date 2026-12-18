# EVENTS-025: plus-minus may be null

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Brief 56 loads games back to 1979-80 (ADR 0058). The NBA has player
plus-minus only from 1996-97, the start of digitized play-by-play. Before
that the dataset's `plusMinusPoints` is blank or 0, and brief 56's survey
says which. Today a blank fails the whole load (`whole_number` raises), and a
0 would be stored as if it were real: it would sit in the plus-minus record
list and feed the Fanwire Rating's fit as data. Null means "not recorded".

## Design (settled here)

- **The rule is by season, not by value.** Before 1996-97 every line is null,
  whatever the file says, because a 0 there cannot be told from a real 0.
  From 1996-97 only a blank is null. If the survey shows the dataset's
  plus-minus starts in another season, the Director amends the constant here
  before the unit starts.
- **Nothing stored changes.** Production holds 2003-04 onward, all of which
  has real values. The migration only drops NOT NULL and rewrites one index
  predicate.
- **The record list filters nulls.** `_player_game(_P.plus_minus)` in
  `records.py` (about line 1485) orders descending, and Postgres puts nulls
  first there. Add the condition through `_player_game`'s existing
  `minimum`-style parameter or a new keyword; keep the index serving it
  (`test_records_indexes.py`).
- **One generated-types change.** The backend unit regenerates
  `schema.d.ts`, because a frontend unit may not write it. The only UI change
  is the box score's dash, which is too small for its own unit.
