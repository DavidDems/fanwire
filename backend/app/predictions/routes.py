"""predictions/ HTTP routes (ADR 0037), the contract fixed by PREDICTIONS-001.

One router-level dependency, require_predictions_enabled, gates every route:
with PREDICTIONS_ENABLED off they answer 404 "Not Found" before auth, body
validation or any session, and stay in the OpenAPI schema. Every status a
route will answer is declared now, so later units fill the stub bodies
(picks PREDICTIONS-003, reads and boards PREDICTIONS-005, the model record
PREDICTIONS-010) without changing openapi.json.
"""

from __future__ import annotations

from datetime import date
from typing import Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import RowMapping
from sqlalchemy.orm import Session

from app.dependencies import get_session
from app.events.service import FinalOutcome, ScheduledOutcome, game_outcomes
from app.predictions.dependencies import get_pick_rate_limiter, require_predictions_enabled
from app.predictions.rate_limit import PickRateLimiter
from app.predictions.schemas import (
    MyPicksOut,
    PickIn,
    PickOut,
    PickRecordOut,
    PredictionBoardOut,
    PredictionGameOut,
    PredictionGamesOut,
    PredictionModelOut,
    VsModelOut,
)
from app.predictions.service import withdraw_pick, write_pick
from app.users.dependencies import get_current_user, get_optional_current_user

router = APIRouter(
    prefix="/predictions",
    tags=["predictions"],
    dependencies=[Depends(require_predictions_enabled)],
)

_SEASON_PATTERN = r"^\d{4}-\d{2}$"

Board = Literal["points", "beat_model"]
Period = Literal["month", "season"]
Scope = Literal["global", "following"]

# Global board minimums (ADR 0040 item 1): settled picks for the points
# boards, disagreements with the model for Beat the model. Following boards
# have none. They move to boards.py with PREDICTIONS-005.
_POINTS_MONTH_MINIMUM = 15
_POINTS_SEASON_MINIMUM = 50
_BEAT_MODEL_MINIMUM = 10

_GAME_NOT_FOUND = "Game not found"
_PICK_LOCKED = "pick_locked"


class Caller(Protocol):
    """The signed-in caller as the pick routes use it: only its id. A
    Protocol, so predictions/ never imports app.users.models."""

    id: int


def _outcome(session: Session, nba_game_id: int) -> ScheduledOutcome:
    """The game's outcome; 404 when game_outcomes does not know it, 409
    pick_locked when it is final (a played game is refused whatever the
    schedule says)."""
    outcome = game_outcomes(session, [nba_game_id]).get(nba_game_id)
    if outcome is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_GAME_NOT_FOUND)
    if isinstance(outcome, FinalOutcome):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=_PICK_LOCKED)
    return outcome


def _pick_out(row: RowMapping) -> PickOut:
    model_prob = row["model_prob"]
    return PickOut(
        id=row["id"],
        nba_game_id=row["nba_game_id"],
        season=row["season"],
        game_date=row["game_date"],
        side=row["picked_side"],
        picked_team_id=row["picked_team_id"],
        points_if_correct=row["points_if_correct"],
        model_prob=None if model_prob is None else float(model_prob),
        status=row["status"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        settled_at=row["settled_at"],
    )


def _board_minimum(board: Board, period: Period, scope: Scope) -> int:
    if scope == "following":
        return 0
    if board == "beat_model":
        return _BEAT_MODEL_MINIMUM
    return _POINTS_MONTH_MINIMUM if period == "month" else _POINTS_SEASON_MINIMUM


@router.get(
    "/games",
    response_model=PredictionGamesOut,
    dependencies=[Depends(get_optional_current_user)],
    responses={status.HTTP_404_NOT_FOUND: {"description": "Season or team not found"}},
)
def list_games(
    season: str = Query(pattern=_SEASON_PATTERN),
    date_from: date | None = None,
    date_to: date | None = None,
    team_id: int | None = None,
) -> PredictionGamesOut:
    return PredictionGamesOut(games=[])


@router.get(
    "/games/{nba_game_id}",
    response_model=PredictionGameOut,
    dependencies=[Depends(get_optional_current_user)],
    responses={status.HTTP_404_NOT_FOUND: {"description": _GAME_NOT_FOUND}},
)
def get_game(nba_game_id: int) -> PredictionGameOut:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_GAME_NOT_FOUND)


@router.put(
    "/picks/{nba_game_id}",
    response_model=PickOut,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": _GAME_NOT_FOUND},
        status.HTTP_409_CONFLICT: {"description": "pick_locked or teams_not_decided"},
        status.HTTP_429_TOO_MANY_REQUESTS: {"description": "pick rate limit exceeded"},
    },
)
def put_pick(
    nba_game_id: int,
    body: PickIn,
    caller: Caller = Depends(get_current_user),
    session: Session = Depends(get_session),
    limiter: PickRateLimiter = Depends(get_pick_rate_limiter),
) -> PickOut:
    # In order: 404, 409 final, 409 teams_not_decided, 429, then the one
    # statement that writes the pick only before the lock (409 when it writes
    # nothing). A comment, not a docstring: FastAPI would publish a docstring.
    outcome = _outcome(session, nba_game_id)
    if outcome.home_team is None or outcome.away_team is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="teams_not_decided")
    if not limiter.is_allowed(caller.id):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail="pick rate limit exceeded"
        )
    team = outcome.home_team if body.side == "home" else outcome.away_team
    row = write_pick(session, user_id=caller.id, game=outcome, side=body.side, team_id=team.id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=_PICK_LOCKED)
    session.commit()
    return _pick_out(row)


@router.delete(
    "/picks/{nba_game_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        status.HTTP_404_NOT_FOUND: {"description": _GAME_NOT_FOUND},
        status.HTTP_409_CONFLICT: {"description": "pick_locked"},
    },
)
def delete_pick(
    nba_game_id: int,
    caller: Caller = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> None:
    # 404, 409 final, then the open pick is hard-deleted before the lock (204,
    # also when there was none); 409 at or after it. Not rate-limited. A
    # comment, not a docstring: FastAPI would publish a docstring in openapi.json.
    outcome = _outcome(session, nba_game_id)
    if not withdraw_pick(session, user_id=caller.id, game=outcome):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=_PICK_LOCKED)
    session.commit()


@router.get(
    "/me/picks",
    response_model=MyPicksOut,
    dependencies=[Depends(get_current_user)],
)
def list_my_picks(
    season: str | None = Query(default=None, pattern=_SEASON_PATTERN),
    state: Literal["open", "settled"] | None = None,
    before_id: int | None = Query(default=None, ge=1),
) -> MyPicksOut:
    return MyPicksOut(picks=[], next_before_id=None)


@router.get(
    "/users/{user_id}/record",
    response_model=PickRecordOut,
    responses={status.HTTP_404_NOT_FOUND: {"description": "User not found"}},
)
def get_user_record(
    user_id: int, season: str | None = Query(default=None, pattern=_SEASON_PATTERN)
) -> PickRecordOut:
    return PickRecordOut(
        won=0, lost=0, voided=0, points=0, accuracy=None, vs_model=VsModelOut(won=0, lost=0)
    )


@router.get(
    "/leaderboards",
    response_model=PredictionBoardOut,
    dependencies=[Depends(get_optional_current_user)],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"description": "sign_in_required: following as a guest"}
    },
)
def get_leaderboard(
    period: Period,
    key: str,
    board: Board = "points",
    scope: Scope = "global",
    before_rank: str | None = None,
) -> PredictionBoardOut:
    return PredictionBoardOut(
        entries=[],
        me=None,
        minimum=_board_minimum(board, period, scope),
        model_row=None,
        next_before_rank=None,
    )


@router.get("/model", response_model=PredictionModelOut)
def get_model() -> PredictionModelOut:
    return PredictionModelOut(
        key=None,
        name=None,
        description=None,
        mov_formula_verified=None,
        backtest=None,
        live=None,
    )
