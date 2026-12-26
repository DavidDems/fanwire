# PERF-006: a current season in the performance dataset

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

The seed's games end in September 2025. On 2026-12-26 the schedule page asked for season 2026-27 and got a 404, and with predictions on the boards would be empty. Those journeys would measure an empty database.

## Notes

- Keep the script's style: bulk `INSERT ... SELECT ... generate_series`, in its one transaction, before `rebuild_record_totals`.
- Times are relative to the database's `now()`. Take the season label from the app's own function; do not write the rule again.
- Read how a scheduled game, a pick and its settlement are stored in `app/events` and `app/predictions`. If the app's settlement can run inside the seed's transaction, call it rather than imitating it.
- perf/fanwire.js reads game ids from `GET /events/games?limit=200`, so check that the k6 `game` scenario still answers 200 for a scheduled game.

Read first: `perf/README.md` and `wiki/GeneralContext/Decisions/0061-performance-measurement-infrastructure.md`.
