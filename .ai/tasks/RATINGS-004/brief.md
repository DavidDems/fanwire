# RATINGS-004: the Fanwire Rating API

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

The pages (FRONTEND-083) and, later, bettors and fantasy players read the
rating through these routes. `/ratings/method` is what makes the rating
"open": its weights and windows are published (ADR 0056 item 4, ADR 0039
item 5's spirit).

## Notes

- Era names: reuse `app.events.service` reads for names and abbreviations.
  Don't join `teams` or `team_eras` from `ratings` (the connection rule).
- Pagination and limits follow the events routes' conventions (0x02c).
