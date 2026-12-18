# RATINGS-003: store and refresh the Fanwire Rating

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

The rating has to be current after every game night and readable cheaply.
The predictions batch already runs after each load under one lock, and
`elo-mov-1`'s `team_ratings` refresh is the pattern: replay everything,
write what changed (0x09b "The live run").

## Design (settled here)

- **Full replay each run.** It is simpler than incremental updates, and a
  corrected old score then flows through automatically. RATINGS-001 measured
  the cost.
- **Three tables, sized for the reads.** There is no per-game history
  table: about 1.4 million rows for a chart nobody has asked for yet. Add it
  when a page needs it.
- **Its own transaction.** A rating failure must never undo settled picks or
  a published forecast.
