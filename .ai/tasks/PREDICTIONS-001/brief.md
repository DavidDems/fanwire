# PREDICTIONS-001: the predictions API contract, behind PREDICTIONS_ENABLED

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

First unit of track 39 (predictions 1, the backend core). ADR 0037 puts game
predictions in a new `predictions` module inside the FastAPI app, behind a
switch that keeps the routes in the OpenAPI schema but answers 404 until the
launch (track 43, `INFRA-012`). This unit fixes the contract first, so the
frontend tracks (`FRONTEND-061` on) generate types from it and never wait on
the implementation. Later units fill the stub bodies: picks (`PREDICTIONS-003`),
reads and boards (`PREDICTIONS-005`), the model record (`PREDICTIONS-010`).
No schema or route name should need to change after this unit; if a later
unit finds it must, that is a contract change and goes back to the Director.

## Design

### The package

```
backend/app/predictions/
  __init__.py
  schemas.py        # this unit: every Pydantic model below
  routes.py         # this unit: the router and the eight operations
  dependencies.py   # this unit: require_predictions_enabled; later, get_pick_rate_limiter
  models.py         # PREDICTIONS-002: the six tables and the trigger
  service.py        # PREDICTIONS-002 (remove_account_predictions), 003 (picks), 005 (reads)
  scoring.py        # PREDICTIONS-003: ScoringRule (Strategy, ADR 0038)
  rate_limit.py     # PREDICTIONS-003: the 300/h pick limiter (media's rate_limit.py shape)
  settlement.py     # PREDICTIONS-004: run(session, event_bus)
  boards.py         # PREDICTIONS-005: the leaderboards
```

### The switch: one dependency, at the router

```python
def require_predictions_enabled(settings: Settings = Depends(get_settings)) -> None:
    if not settings.predictions_enabled:
        raise HTTPException(status_code=404, detail="Not Found")

router = APIRouter(
    prefix="/predictions",
    tags=["predictions"],
    dependencies=[Depends(require_predictions_enabled)],
)
```

FastAPI runs router-level dependencies before a route's own, so with the flag
off the 404 comes before `get_current_user` (no 401 leaks the route's
existence, and no session is opened) and before body validation (a bad
`side` is 404, not 422). `"Not Found"` is FastAPI's own detail for an unknown
path, so a disabled route looks absent. `get_settings` is the one place
Settings is built (`app/dependencies.py`); tests override it with
`app.dependency_overrides[get_settings] = lambda: Settings(database_url="postgresql+psycopg://unused", predictions_enabled=...)`.

### Routes (all under `/predictions`)

| Route | Caller | Answers (final behaviour; the unit that builds it) |
|---|---|---|
| `GET /games?season=&date_from=&date_to=&team_id=` | optional | `PredictionGamesOut` (`{"games": [...]}`); 404 "Season or team not found"; 422 (005) |
| `GET /games/{nba_game_id}` | optional | `PredictionGameOut`; 404 "Game not found" (005) |
| `PUT /picks/{nba_game_id}` body `PickIn` | active | 200 `PickOut`; 404 "Game not found"; 409 `pick_locked` / `teams_not_decided`; 422; 429 "pick rate limit exceeded" (003) |
| `DELETE /picks/{nba_game_id}` | active | 204; 404 "Game not found"; 409 `pick_locked` (003) |
| `GET /me/picks?season=&state=&before_id=` | active | `MyPicksOut`, 25 a page, newest id first (005) |
| `GET /users/{user_id}/record?season=` | none | `PickRecordOut`; 404 "User not found" (005) |
| `GET /leaderboards?board=&period=&key=&scope=&before_rank=` | optional | `PredictionBoardOut`; 401 `sign_in_required` for `following` as a guest; 422 (005) |
| `GET /model` | none | `PredictionModelOut`, all null until `PREDICTIONS-010` |

Declare every status in `responses=` now (409, 429 on PUT; 409 on DELETE;
401 on leaderboards), so the later units don't change `openapi.json`.

### Schemas

Names are prefixed where a short name would collide with an existing
component (`LeaderBoardOut`, `RecordOut` and `GameOut` are events'). A
duplicated name makes FastAPI emit `app__predictions__schemas__X`, which the
generated TypeScript then carries forever. The criteria list every field.

- Probabilities (`home_win_prob`, `model_prob`), the community shares and
  `accuracy` are `float` in the API, rounded to 4 decimal places. The database stores `numeric(5,4)`, and Pydantic v2 would
  serialize a `Decimal` as a JSON string; convert at the boundary.
- `PredictionBoardOut.next_before_rank` is added to the draft's
  `{entries, me, minimum, model_row}`. `before_rank` and `next_before_rank`
  are an **opaque keyset cursor string**, not a rank: a page boundary can fall
  inside a tie, so the cursor is the last row's full sort key (points,
  accuracy, username, user id), encoded by `PREDICTIONS-005` (its brief has
  the format). The name is the draft's; the frontend never parses it.
- `/me/picks` items are `MyPickOut`, richer than `PickOut` (the profile list
  shows the teams without a second call): `picked_team` and `opponent` reuse
  events' `TeamRefOut` component, so the generated type is shared. 25 a page,
  newest id first; `state=settled` means won, lost or void.
- `my_pick` on a game read is `PickOut`, whose `id` is what sharing a pick
  (`POSTS-011`) sends.
- `LiveRecordOut.small_sample` is in the contract now because ADR 0039 item 4
  and brief 41 want "a live sample under 100 games says so", and adding it in
  41 would regenerate the types. For the same reason `PredictionModelOut`
  carries `mov_formula_verified` (ADR 0040 item 8: a margin formula that
  could not be confirmed against 538's data is marked unverified on the
  record page) and `BacktestOut` carries `log_loss`. All null until
  `PREDICTIONS-010`.
- `minimum` in the stub: 15 for `board=points&period=month&scope=global`, 50
  for `points`/`season`/`global`, 10 for `beat_model` (global, season), 0 for
  any `scope=following` (ADR 0040 item 1). The constants live in `routes.py`
  for now and move to `boards.py` in `PREDICTIONS-005`.

- `community` is `{home_share, away_share, picks}` (the frontend shows
  "64 % of fans picked BOS"), null before the lock.
- `LiveRecordOut.won` counts the games whose favourite won, a 0.5 forecast
  counting half (track 41's accuracy rule), so it is a number.

### Settled here (the draft left them open)

- `season` is required on `GET /games` (the frontend asks per season, as the
  schedule route does) and on nothing else. `period` and `key` are required
  on `/leaderboards`; `board` defaults to `points`, `scope` to `global`.

## Traps

- **Malformed JSON is still 422 with the flag off.** FastAPI reads and decodes
  the body before it solves dependencies; only field validation comes after.
  The test sends valid JSON with a bad value (`{"side": "middle"}`).
- **The export must not build Settings.** `scripts/export_openapi.py` imports
  `app.main` with nothing configured; the dependency reads `get_settings`
  at request time only.
- **Regenerate both contract files.** CI's `openapi-drift` job regenerates
  `backend/openapi.json` and `frontend/src/api/schema.d.ts` and fails on any
  difference. Brief 39 says the track changes no frontend file; this one
  generated file is the exception, and nothing else in `frontend/` changes.
- **`test_route_auth.py`** walks every write route: PUT and DELETE must have
  `get_current_user` in their dependency tree.
- Roles: tests are `test_agent`; `app/`, `openapi.json` and `schema.d.ts` are
  `code_agent`; `0x09` and `0x00` are `context_maintainer`.

## Director follow-ups

- `wiki/GeneralContext/index.md` module map gains the `predictions/` row
  pointing at `0x09-predictions.md`.
