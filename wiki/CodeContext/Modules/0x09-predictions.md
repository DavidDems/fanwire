---
type: reference
---

# 0x09 — Predictions

**Agent-facing.** Current-state only. Module boundaries and the connection rule are in [[0x00-architecture]] (not repeated here). The decisions are [[wiki/GeneralContext/Decisions/0037-predictions-module-and-batch-lambda|ADR 0037]] (the module and the switch), [[wiki/GeneralContext/Decisions/0038-picks-scoring-and-leaderboards|ADR 0038]] (picks, scoring, boards) and [[wiki/GeneralContext/Decisions/0040-predictions-track-answers|ADR 0040]] (the human's answers).

`predictions/` lets a user pick the winner of an upcoming NBA game, locks the pick at tip-off, settles it into a points ledger and serves the boards. `PREDICTIONS-001` fixed the API contract before any behaviour, so the frontend can generate its types early; later units fill the stub bodies without changing a route or a schema name. A change to either is a contract change and goes back to the Director.

## The package

| File | Unit | Holds |
|---|---|---|
| `__init__.py`, `schemas.py`, `routes.py`, `dependencies.py` | `PREDICTIONS-001` | the contract, the router, the switch |
| `models.py` | `PREDICTIONS-002` | the six tables and the `model_predictions` trigger |
| `service.py` | `PREDICTIONS-002`, `-003`, `-005` | account removal, picks, reads |
| `scoring.py`, `rate_limit.py` | `PREDICTIONS-003` | `ScoringRule` (Strategy), the 300-an-hour pick limiter |
| `settlement.py` | `PREDICTIONS-004` | settlement |
| `boards.py` | `PREDICTIONS-005` | the leaderboards |

## The switch

`Settings.predictions_enabled` (`PREDICTIONS_ENABLED`, default false). One dependency reads it: `app.predictions.dependencies.require_predictions_enabled`, attached once at the router (`APIRouter(prefix="/predictions", tags=["predictions"], dependencies=[...])`). Off, every route answers 404 `{"detail": "Not Found"}`, exactly what an unknown path answers. FastAPI runs router dependencies first, so the 404 comes before auth (no 401 reveals the route), before body validation (a bad `side` is 404, not 422) and before any session opens. Malformed JSON is still 422, since the body is decoded before dependencies run. The routes stay in the OpenAPI schema either way.

## Routes (under `/predictions`)

| Route | Caller | Answers |
|---|---|---|
| `GET /games?season=&date_from=&date_to=&team_id=` | optional | `PredictionGamesOut`; 404 "Season or team not found"; 422 |
| `GET /games/{nba_game_id}` | optional | `PredictionGameOut`; 404 "Game not found" |
| `PUT /picks/{nba_game_id}`, body `PickIn` | active | 200 `PickOut`; 404 "Game not found"; 409 `pick_locked` / `teams_not_decided`; 422; 429 "pick rate limit exceeded" |
| `DELETE /picks/{nba_game_id}` | active | 204; 404 "Game not found"; 409 `pick_locked` |
| `GET /me/picks?season=&state=&before_id=` | active | `MyPicksOut`, 25 a page, newest id first; `state` is `open` or `settled` (won, lost or void) |
| `GET /users/{user_id}/record?season=` | none | `PickRecordOut`; 404 "User not found" |
| `GET /leaderboards?board=&period=&key=&scope=&before_rank=` | optional | `PredictionBoardOut`; 401 `sign_in_required` for `following` as a guest; 422 |
| `GET /model` | none | `PredictionModelOut` |

"Active" is `get_current_user`, "optional" `get_optional_current_user`; both are attached in the route decorator. `season` is `^\d{4}-\d{2}$` wherever it is taken, and required only on `GET /games`. `board` defaults to `points` and `scope` to `global`; `period` (`month`, `season`) and `key` are required. `before_rank` and `next_before_rank` are an opaque keyset cursor (`PREDICTIONS-005` encodes it). Every status above is declared in `responses=` now, so the later units don't change `backend/openapi.json`.

**Stub bodies** until the units fill them: `/games` is `{"games": []}`; `/games/{id}` and both pick writes are 404 "Game not found"; `/me/picks` is an empty last page; `/record` is zeros with `accuracy` null; `/leaderboards` is empty with `minimum` per the rule below; `/model` is all null until `PREDICTIONS-010`.

**Board minimums** (ADR 0040 item 1): 15 settled picks for `points`/`month`, 50 for `points`/`season`, 10 for `beat_model`, 0 for any `following` board. The constants are in `routes.py` until `PREDICTIONS-005` moves them to `boards.py`.

## Schemas

`PickIn`, `PickOut`, `OurPredictionOut`, `PickPointsOut`, `CommunitySplitOut`, `PredictionGameOut`, `PredictionGamesOut`, `MyPickOut`, `MyPicksOut`, `VsModelOut`, `PickRecordOut`, `PredictionBoardUserOut`, `PredictionBoardEntryOut`, `PredictionBoardMeOut`, `PredictionModelRowOut`, `PredictionBoardOut`, `CalibrationBinOut`, `BacktestOut`, `LiveRecordOut`, `PredictionModelOut`. `tests/predictions/test_contract.py` pins each one's fields.

- Names are prefixed where a short name would collide with an events component (`LeaderBoardOut`, `RecordOut`, `GameOut`); a duplicate would make FastAPI emit `app__predictions__schemas__X` into the generated types.
- `MyPickOut.picked_team` and `opponent` reuse `app.events.schemas.TeamRefOut`; `PredictionBoardUserOut` reuses `app.users.schemas.AvatarInnerColor` and `AvatarOuterColor`. Importing another module's schemas is allowed; its models are not.
- Probabilities (`home_win_prob`, `model_prob`), the community shares (0..1) and every `accuracy` are JSON numbers rounded to 4 decimal places at validation, never `Decimal` strings (the tables store `numeric(5,4)`).

## Connection rule

No file under `app/predictions/` imports `app.events.models`, `app.users.models`, `app.posts.models`, `app.media.models` or `app.notifications.models`. `tests/predictions/test_boundary.py` reads the package's import lines to pin it, for every later unit. Game data comes through `app.events.service`'s read interface (`EVENTS-023`), users through `app.users.service` (`USERS-012`).
