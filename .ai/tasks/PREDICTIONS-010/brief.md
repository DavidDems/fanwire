# PREDICTIONS-010: the model's record (`GET /predictions/model`) and the boards' ghost row

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 41 deliverable 4. ADR 0039 items 3-4: two records shown separately,
never merged, each with its accuracy, calibration, Brier and n, and a live
sample under 100 games says so. The frontend (FRONTEND-063's record page,
FRONTEND-062's "How accurate is this?") fills its numbers from this route,
never from typed text (`41-elo-model-spec.md` "Wording"). The ghost row is
`39-predictions-design.md`'s gaming check: "Our prediction, if it picked
every game", so a user can see whether they beat it.

## Design

- **Read-only, computed on read.** The live record is at most a few
  thousand rows a season: select the featured model's final rows' two
  columns (`home_win_prob`, `home_won`) and call `metrics`. No new table, no
  cache. The backtest half is the stored row 009 wrote; this route never runs
  a backtest.
- **"Frozen, final"** means status `final` (settlement set it from the
  stored result, so its tip-off has passed and the trigger froze it). `open`
  rows aren't decided; `void` rows count for nothing (ADR 0039 item 1).
- **`since`** is the day the live record began: the earliest `computed_at` of
  any prediction of the model, as a US Eastern date. It feeds the wording
  "Since launch (date): x of y".
- **Two accuracies, on purpose.** The record uses `metrics.accuracy` (half
  credit at exactly 0.5). The ghost row is a player on a board, so it picks a
  side (home at 0.5) and is won or lost like a user, and its accuracy is
  won / (won + lost), as users' are. Don't merge them.
- **The ghost's points go through `ScoringRule`** with its own p for its side.
  Since that side always has p >= 0.5, every correct ghost pick is worth 10
  (ADR 0038 item 2): it never earns the upset bonus. Calling the rule rather
  than writing 10 keeps one source of the scoring, so a later rule (a new ADR)
  changes the ghost too.
- **Period.** Users' picks fall in the period of their game's US Eastern
  date (ADR 0038 item 4; `picks.game_date`). `model_predictions` has no ET
  date column, only `tipoff_at` (timestamptz), so convert it with
  `zoneinfo("America/New_York")`. A time-TBD game's `tipoff_at` is 00:00 ET
  on its date (009), so it lands on the right day. Season uses the stored
  `season`.
- **Beat the model:** `model_row` null. The board counts picks where a user
  took the side the model rated under 0.5; the model can't.
- **Scope:** the same ghost row on global and following boards; it is the
  model's record for the period, independent of who is listed.

## Schema coordination

PREDICTIONS-001 fixed the contract as `{key, name, description, backtest:
{...}, live: {since, games, accuracy, brier, calibration}}`
(`39-predictions-data.md` "API contract"). ADR 0039 needs the small-sample
signal, which that sketch lacks. If 001 already has `small_sample` (and
`backtest.log_loss`, for track 44), nothing changes in the schema; if not,
this unit adds them and regenerates `backend/openapi.json`
(`python scripts/export_openapi.py` from `backend/`; CI fails on drift). Name
it in the PR so FRONTEND-061's generated types are refreshed.

## Traps

- **Statement counts:** the leaderboard already has a pinned count from
  PREDICTIONS-005. The ghost row adds exactly one statement; update nothing
  else in 005's query plan.
- **Decimal to float:** `home_win_prob` comes back as `Decimal`; convert
  before `metrics` (it takes floats) and compare the 0.5 threshold on the
  `Decimal` (`>= Decimal("0.5")`), so 0.5000 is home.
- **The month boundary test** is the one that catches a UTC date: 03:30Z on
  1 December is 22:30 ET on 30 November.
- **No featured model:** keep whatever 005 answers (don't invent a new
  status code here).
- **The flag:** routes stay 404 when it is off; tests set it on through the
  settings fixture 001 introduced.
- Roles: tests are `test_agent`; the predictions code and `openapi.json` are
  `code_agent`; `0x09` is `context_maintainer`.

## Director follow-ups

- `wiki/GeneralContext/index.md` Current state: track 41 done (one line).
- Backlog: close "Predictions track 41".
