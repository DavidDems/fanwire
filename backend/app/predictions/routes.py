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
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.predictions.dependencies import require_predictions_enabled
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
    dependencies=[Depends(get_current_user)],
    responses={
        status.HTTP_404_NOT_FOUND: {"description": _GAME_NOT_FOUND},
        status.HTTP_409_CONFLICT: {"description": "pick_locked or teams_not_decided"},
        status.HTTP_429_TOO_MANY_REQUESTS: {"description": "pick rate limit exceeded"},
    },
)
def put_pick(nba_game_id: int, body: PickIn) -> PickOut:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_GAME_NOT_FOUND)


@router.delete(
    "/picks/{nba_game_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(get_current_user)],
    responses={
        status.HTTP_404_NOT_FOUND: {"description": _GAME_NOT_FOUND},
        status.HTTP_409_CONFLICT: {"description": "pick_locked"},
    },
)
def delete_pick(nba_game_id: int) -> None:
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_GAME_NOT_FOUND)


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
