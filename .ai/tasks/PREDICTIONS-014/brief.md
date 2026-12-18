# PREDICTIONS-014: lineup-elo-1

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

The simulation found a lineup forecast beats team Elo by about 0.002–0.003
Brier, because injuries, trades and rookies are seen through who plays
(ratings-research Finding 4). RATINGS-002 measured it on real data. This
puts it on the same footing as every model: a version with a record.

## Notes

- No injury feed: the projection is recent minutes. A late scratch is a
  known weakness, and the methodology page should say so.
- ADR 0039 item 1 still holds: forecasts are written before tip-off and
  never changed after it.
