---
type: decision
---

# 0049 - Predictions: the UI first, forecasts in dev, and an early launch

Decision: 2026-11-30, the human (items 1–3) and the Director (items 4–9,
defaults from an audit of the UI specs against track 39 as built). Builds on
ADRs [0040](0040-predictions-track-answers.md),
[0046](0046-scraper-and-predictions-readiness.md) and
[0048](0048-predictions-unit-spec-answers.md). **Amends ADR 0040 item 18 and
ADR 0046 item 1** (when the launch comes); every other item of theirs stands.

## Context

Tracks 42 and 43 (`FRONTEND-061`–`068`, `INFRA-012`) were specified before
track 39 was built, to run after tracks 40 and 41. An audit of those specs
against track 39's code found two things.

First, every UI unit works on track 39 alone. Settlement runs by hand in dev
(`scripts/predictions_run.py settle`), and it publishes `PicksSettled` in
process, so the settled notification appears in dev as soon as
`NOTIFICATIONS-003` handles it. `NOTIFICATIONS-003` and `POSTS-011` are listed
under track 40 but need only track 39. What really waits for track 40 is
settlement that runs by itself (`EVENTS-024`, `PREDICTIONS-006`,
`INFRA-011`). What waits for track 41 is the forecast numbers, the record
page's figures and the leaderboard's ghost row.

Second, the specs had drifted from the built contract. `GET
/predictions/games` requires `season`. Probabilities are JSON numbers. A
final game is never `locked`, and `my_pick` is never `void`. Boards page with
an opaque cursor, and `me` already carries `picks_to_qualify` and
`needs_verified_email`. The model record has `mov_formula_verified`,
`live.won` and `live.small_sample`. `MyPickOut` carries `picked_team` and
`opponent`. The corrections are in the specs; this record holds the choices
they imply.

## Choice

**The human's answers**

1. **The predictions UI is built before tracks 40 and 41.** The order:
   - track 39 lands on `main`;
   - `FRONTEND-061` and `PREDICTIONS-011`, side by side;
   - `FRONTEND-062`, `063`, `064`, `065`, `066` and `067`, in that order;
   - `NOTIFICATIONS-003` and `POSTS-011`, pulled forward from track 40. Either
     may run any time after track 39, beside the frontend units, but
     `POSTS-011` never runs at the same time as `FRONTEND-068`, because both
     write `features/compose/` and `features/feed/previews/`;
   - `FRONTEND-068`, then the launch, `INFRA-012`;
   - the rest of track 40 (`EVENTS-024`, `PREDICTIONS-006`, `INFRA-011`), then
     track 41 (`PREDICTIONS-007`–`010`).

   `NOTIFICATIONS-003` now waits for `PREDICTIONS-004`, whose
   `settlement.publish` already fixes the `PicksSettled` detail, not for
   `PREDICTIONS-006`.
2. **Forecasts in dev come from a new dev-only unit, `PREDICTIONS-011`.** It
   adds `backend/scripts/seed_dev_predictions.py`, which refuses to run unless
   `ENVIRONMENT` is `development` or `perf`. It registers a featured model,
   `dev-fixture`, and writes a forecast for every upcoming game in the next 7
   days. `--unfeature` hands the featured flag back. Testers rerun it daily,
   as they run `settle`, because a forecast must exist before tip-off (ADR
   0039 item 1).
3. **Predictions launch in production as soon as the last UI unit lands.**
   `INFRA-012` starts once `FRONTEND-068` has merged and deployed. It does
   not wait for track 40, track 41 or the scraper (`38`) being live. This
   amends ADR 0040 item 18 ("Launch when track 43 is done"), which tied the
   launch to all of tracks 39–43, and ADR 0046 item 1 ("Only track 43's
   launch unit waits for `38` to be live"). The Director recommended waiting
   for all of 40 and 41; the human chose the early launch.

**Defaults the Director took** (the human can overturn any of them on the
PR)

4. **A final game whose pick is not yet settled reads "Locked".** Until
   settlement runs, the pick's status stays `open` while the game is final.
   The schedule's final card and the profile's pick list show "You picked BOS"
   and "Locked" (`FRONTEND-064`, `FRONTEND-067`).
5. **An unconfirmed margin formula is marked from its field.** When
   `/predictions/model` returns `mov_formula_verified` false, the record page
   adds "The margin-of-victory formula could not be confirmed against
   FiveThirtyEight's published ratings." True or null adds nothing
   (`FRONTEND-063`; ADR 0048 item 11).
6. **The compose summary for a shared pick names only the picked team**:
   "Your pick: Boston Celtics · +14". The game read it checks carries no team
   names, and a second read for the opponent isn't worth it (`FRONTEND-068`).
7. **The pick preview on a post card has no game link in v1.**
   `POSTS-011`'s preview carries no `games.id` (`FRONTEND-068`).
8. **`dev-fixture` never reaches production.** The script refuses outside
   development and perf. In dev it must be unfeatured before
   `PREDICTIONS-009`'s migration registers `elo-mov-1` as featured, or
   `alembic upgrade head` fails on the partial unique index
   `ux_prediction_models_featured`. `--unfeature` also retires it, so
   `PREDICTIONS-009`'s run never meets a live model missing from its
   registry. `docker compose down` is the other way out: dev Postgres has no
   volume.
9. **The forecast's forbidden words cover only its own copy.** `FRONTEND-062`'s
   rule against "tip", "lock", "odds" and "bet" applies to the forecast
   components. The pick control's "Locks…" and "Locked" (ADR 0040) are not
   forecast copy.

## Consequences

- **Until track 40, production picks don't settle.** The `settle` command
  runs only where the database is reachable, and production's database is
  not reachable from outside its VPC. So picks stay "Locked" after their
  games end: no points, no settled notification, and empty boards. Settlement takes in every open pick, so
  `INFRA-011`'s first run settles all of them at once, and nothing is lost.
- **Until track 41, production has no forecasts.** "Our prediction" renders
  nothing, and every pick is worth 10 points. The record page shows only its
  empty states, Beat the model stays empty and there is no ghost row. A pick
  saved before track 41 has no `model_prob`, so it never counts on Beat the
  model or in "vs our prediction", even after track 41 lands.
- **The human accepts both.** The users are a small group of testers, with no
  public users to protect.
- The record page's empty-state line "The live record starts at launch."
  (`FRONTEND-063`) is no longer exact: the live record starts when track 41's
  model first runs in production. It stays as written until the human words a
  replacement.
- The UI units are exercised in dev with the Kaggle refresh loaded by
  `scripts/load_nba_history.py`, `seed_dev_predictions.py` for forecasts and
  `predictions_run.py settle` by hand. With 3 or 4 test accounts, the Global
  boards stay empty until someone has 15 settled picks in a month and a
  verified email, while Following fills from the first settled pick.
- Specs changed: `FRONTEND-061`–`064` and `066`–`068`, `NOTIFICATIONS-003`,
  `POSTS-011`, `INFRA-012` and `PREDICTIONS-009`'s brief; `PREDICTIONS-011`
  is new. Briefs 29 and 40–43, `TODO/02-backlog.md` and the index follow the
  new order. `FRONTEND-065`'s spec has no drift and is unchanged.
