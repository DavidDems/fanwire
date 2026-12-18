# FRONTEND-082: older seasons on the stats pages

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

After the 1979-80 load, 24 seasons have no team ratings (`elo-mov-1`
replays from 2003-04, ADR 0039), so `SeasonLevel`'s "Elo" column would be a
column of dashes. The era names arrive from the API (EVENTS-026), and the
box score's plus-minus dash came with EVENTS-025. This unit checks the
pages hold together for an old season, and hides the empty rating column.

## Notes

- `useTeamRatings(season)` (`api/ratings.ts`) returns undefined while
  pending or failed. Decide in the tests whether an empty list maps to
  undefined there or is checked at the two call sites. Either way, one rule.
- Brief 54 later relabels and repoints this column to the Fanwire Rating
  (FRONTEND-083); keep the rule independent of the label.
