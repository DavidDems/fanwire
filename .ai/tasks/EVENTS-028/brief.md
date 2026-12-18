# EVENTS-028: plus-minus on the player profile

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

The human: plus-minus is shown on the player profile, but only the Fanwire
Rating is ranked (ADR 0056 item 3). Box scores already show per-game
plus-minus (EVENTS-025's dash covers the old seasons); this adds the season
and career figures.

## Notes

- The average divides by `plus_minus_games`, not by games played, so a
  season half-recorded is not diluted.
- No records list for season plus-minus: that would rank a fact, which the
  human ruled out.
