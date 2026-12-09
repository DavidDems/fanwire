"""predictions/ HTTP routes (ADR 0037), the contract fixed by PREDICTIONS-001.

One router-level dependency, require_predictions_enabled, gates every route:
with PREDICTIONS_ENABLED off they answer 404 "Not Found" before auth, body
validation or any session, and stay in the OpenAPI schema. Every status a
route will answer is declared now, so later units fill the stub bodies
(picks PREDICTIONS-003, reads and boards PREDICTIONS-005, the model record
PREDICTIONS-010) without changing openapi.json.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Literal, Protocol

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.dependencies import get_session, get_settings
from app.events.service import FinalOutcome, ScheduledOutcome, game_outcomes, season_schedule
from app.predictions import boards
from app.predictions.boards import Board, Period, Scope
from app.predictions.dependencies import get_pick_rate_limiter, require_predictions_enabled
from app.predictions.model_record import model_record
from app.predictions.rate_limit import PickRateLimiter
from app.predictions.ratings import season_ratings
from app.predictions.schemas import (
    MyPicksOut,
    PickIn,
    PickOut,
    PickRecordOut,
    PredictionBoardOut,
    PredictionGameOut,
    PredictionGamesOut,
    PredictionModelOut,
    SeasonRatingsOut,
)
from app.predictions.service import (
    GameToRead,
    my_picks,
    outcome_to_read,
    pick_out,
    pick_record,
    read_games,
    schedule_game_to_read,
    withdraw_pick,
    write_pick,
)
from app.settings import Settings
from app.users.dependencies import get_current_user, get_optional_current_user
from app.users.service import get_public_profiles

router = APIRouter(
    prefix="/predictions",
    tags=["predictions"],
    dependencies=[Depends(require_predictions_enabled)],
)

_SEASON_PATTERN = r"^\d{4}-\d{2}$"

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


def _void_after(settings: Settings) -> timedelta:
    """How long past its lock an unplayed game reads as locked before void,
    read per request as settlement reads it."""
    return timedelta(hours=settings.prediction_void_after_hours)


@router.get(
    "/games",
    response_model=PredictionGamesOut,
    responses={status.HTTP_404_NOT_FOUND: {"description": "Season or team not found"}},
)
def list_games(
    season: str = Query(pattern=_SEASON_PATTERN),
    date_from: date | None = None,
    date_to: date | None = None,
    team_id: int | None = None,
    caller: Caller | None = Depends(get_optional_current_user),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> PredictionGamesOut:
    # The season's games through season_schedule, in its order, leaving out
    # games with an undecided team. A comment, not a docstring: FastAPI
    # would publish a docstring in openapi.json.
    if date_from is not None and date_to is not None and date_from > date_to:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="date_from is after date_to",
        )
    schedule = season_schedule(
        session, season, team_id=team_id, date_from=date_from, date_to=date_to
    )
    if schedule is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Season or team not found"
        )
    games = [
        game
        for game in (schedule_game_to_read(season, item) for item in schedule.games)
        if game is not None
    ]
    return PredictionGamesOut(
        games=read_games(
            session,
            games,
            caller_id=None if caller is None else caller.id,
            void_after=_void_after(settings),
        )
    )


@router.get(
    "/games/{nba_game_id}",
    response_model=PredictionGameOut,
    responses={status.HTTP_404_NOT_FOUND: {"description": _GAME_NOT_FOUND}},
)
def get_game(
    nba_game_id: int,
    caller: Caller | None = Depends(get_optional_current_user),
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> PredictionGameOut:
    # One game through game_outcomes; 404 when absent or a team is undecided.
    outcome = game_outcomes(session, [nba_game_id]).get(nba_game_id)
    game: GameToRead | None = None if outcome is None else outcome_to_read(outcome)
    if game is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=_GAME_NOT_FOUND)
    (view,) = read_games(
        session,
        [game],
        caller_id=None if caller is None else caller.id,
        void_after=_void_after(settings),
    )
    return view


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
    return pick_out(row)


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


@router.get("/me/picks", response_model=MyPicksOut)
def list_my_picks(
    season: str | None = Query(default=None, pattern=_SEASON_PATTERN),
    state: Literal["open", "settled"] | None = None,
    before_id: int | None = Query(default=None, ge=1),
    caller: Caller = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> MyPicksOut:
    return my_picks(session, caller.id, season=season, state=state, before_id=before_id)


@router.get(
    "/users/{user_id}/record",
    response_model=PickRecordOut,
    responses={status.HTTP_404_NOT_FOUND: {"description": "User not found"}},
)
def get_user_record(
    user_id: int,
    season: str | None = Query(default=None, pattern=_SEASON_PATTERN),
    session: Session = Depends(get_session),
) -> PickRecordOut:
    # 404 for an unknown or deactivated user, then settled picks only.
    if user_id not in get_public_profiles(session, [user_id]):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return pick_record(session, user_id, season)


@router.get(
    "/leaderboards",
    response_model=PredictionBoardOut,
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
    caller: Caller | None = Depends(get_optional_current_user),
    session: Session = Depends(get_session),
) -> PredictionBoardOut:
    try:
        return boards.leaderboard(
            session,
            board=board,
            period=period,
            key=key,
            scope=scope,
            before_rank=before_rank,
            viewer_id=None if caller is None else caller.id,
        )
    except boards.BoardRequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except boards.SignInRequired as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="sign_in_required"
        ) from exc


@router.get("/model", response_model=PredictionModelOut)
def get_model(session: Session = Depends(get_session)) -> PredictionModelOut:
    # The featured model's stored backtest and its live record, computed on
    # read; the all-null body when none is featured. A comment, not a
    # docstring: FastAPI would publish a docstring in openapi.json.
    return model_record(session)


@router.get("/seasons/{season}/ratings", response_model=SeasonRatingsOut)
def get_season_ratings(
    season: str = Path(pattern=_SEASON_PATTERN),
    session: Session = Depends(get_session),
) -> SeasonRatingsOut:
    # The featured model's latest rating per team in the season (Elo, shown
    # on Stats); no teams when none is featured or the season has no rows.
    return season_ratings(session, season)
