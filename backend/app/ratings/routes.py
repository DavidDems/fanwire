"""Public, read-only /ratings routes (RATINGS-004): no auth, the same for every
caller, rewritten once a night, so every response is cacheable for five
minutes. Each takes a fixed number of statements whatever the data's size.
Names and team eras come from `app.events.service`, never its tables."""

from __future__ import annotations

import dataclasses
import importlib
from decimal import Decimal
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response
from sqlalchemy import ColumnElement, Select, and_, func, select
from sqlalchemy.orm import Session

from app.dependencies import get_session
from app.events import service as events
from app.ratings import params as params_module
from app.ratings.models import PlayerRating, PlayerSeasonRating, TeamSeasonRating
from app.ratings.schemas import (
    FitOut,
    MethodOut,
    ParamsOut,
    PlayerRatingDetailOut,
    PlayerRatingRowOut,
    PlayerRatingsOut,
    PlayerSeasonRatingOut,
    Scope,
    TeamRatingRowOut,
    TeamRatingsOut,
)

CACHE_CONTROL = "public, max-age=300"
SEASON_PATTERN = r"^\d{4}-\d{2}$"
MAX_ID = 2**63 - 1
METHOD_VERSION = 1

INPUTS = [
    "Box-score counting stats of every player's played minutes, per 100 possessions",
    "The minutes on court of both lineups, from the game's player lines",
    "The opponent's team strength and the home edge (none in a cup final)",
    "How much of the player has been seen: new players move faster",
    (
        "Plus-minus, from 1996-97, only as a fitting target on the fit seasons; "
        "it is never an input to a rating"
    ),
]


def _cached(response: Response) -> None:
    response.headers["Cache-Control"] = CACHE_CONTROL


router = APIRouter(prefix="/ratings", tags=["ratings"], dependencies=[Depends(_cached)])


def _whole(value: Decimal) -> int:
    return int(value.quantize(Decimal(1)))


def _previous(season: str) -> str:
    start = int(season[:4]) - 1
    return f"{start}-{(start + 1) % 100:02d}"


def _player_seasons(session: Session) -> list[str]:
    return sorted(session.scalars(select(PlayerSeasonRating.season).distinct()))


def _team_seasons(session: Session) -> list[str]:
    return sorted(session.scalars(select(TeamSeasonRating.season).distinct()))


def _current_players(latest: str) -> ColumnElement[bool]:
    """The filter for the players who played in the latest or previous season."""
    return PlayerRating.last_season.in_([latest, _previous(latest)])


@router.get("/players", response_model=PlayerRatingsOut)
def list_players(
    scope: Scope = "current",
    season: Annotated[str | None, Query(pattern=SEASON_PATTERN)] = None,
    include_provisional: bool = False,
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0, le=100_000),
    session: Session = Depends(get_session),
) -> PlayerRatingsOut:
    seasons = _player_seasons(session)
    latest = seasons[-1] if seasons else None
    if scope == "season" and (season is None or season not in seasons):
        raise HTTPException(status_code=422, detail="Unknown season")
    if scope != "season":
        season = None
    if latest is None:
        return PlayerRatingsOut(scope=scope, season=None, total=0, items=[])

    season_row = PlayerSeasonRating
    rating: Any
    shown_season: Any
    if scope == "season":
        rating = season_row.end_rating
        shown_season = season_row.season
        ranked = select(PlayerRating.player_id).join(
            season_row,
            and_(season_row.player_id == PlayerRating.player_id, season_row.season == season),
        )
    elif scope == "current":
        rating = PlayerRating.rating
        shown_season = PlayerRating.last_season
        ranked = (
            select(PlayerRating.player_id)
            .join(
                season_row,
                and_(
                    season_row.player_id == PlayerRating.player_id,
                    season_row.season == PlayerRating.last_season,
                ),
            )
            .where(_current_players(latest))
        )
    else:
        rating = PlayerRating.peak_rating
        shown_season = PlayerRating.peak_season
        ranked = (
            select(PlayerRating.player_id)
            .join(
                season_row,
                and_(
                    season_row.player_id == PlayerRating.player_id,
                    season_row.season == PlayerRating.peak_season,
                ),
            )
            .where(PlayerRating.peak_rating.is_not(None))
        )
    seconds = PlayerRating.seconds_seen if scope == "current" else season_row.seconds
    provisional = PlayerRating.provisional if scope == "current" else season_row.provisional
    ranked_query = ranked.add_columns(
        func.rank().over(order_by=rating.desc()).label("rank"),
        func.count().over().label("total"),
        rating.label("rating"),
        shown_season.label("season"),
        season_row.team_id.label("team_id"),
        seconds.label("seconds"),
        provisional.label("provisional"),
    )
    if not include_provisional:
        ranked_query = ranked_query.where(provisional.is_(False))
    rows = session.execute(
        ranked_query.order_by(rating.desc(), PlayerRating.player_id).limit(limit).offset(offset)
    ).all()
    names = events.player_names(session, [row.player_id for row in rows])
    eras = events.team_eras(session)
    items = [
        PlayerRatingRowOut(
            rank=row.rank,
            player_id=row.player_id,
            name=names.get(row.player_id, ""),
            rating=_whole(row.rating),
            team_id=row.team_id,
            team_abbreviation=eras.of(row.team_id, row.season).abbreviation,
            season=row.season,
            seconds=row.seconds,
            provisional=row.provisional,
        )
        for row in rows
    ]
    total = rows[0].total if rows else _count_beyond(session, ranked_query)
    return PlayerRatingsOut(
        scope=scope,
        season=season if scope == "season" else (latest if scope == "current" else None),
        total=total,
        items=items,
    )


def _count_beyond(session: Session, query: Select[tuple[int]]) -> int:
    """The total when the page is past the end (no row carries it)."""
    return session.scalar(select(func.count()).select_from(query.subquery())) or 0


@router.get("/players/{player_id}", response_model=PlayerRatingDetailOut)
def get_player(
    player_id: Annotated[int, Path(ge=1, le=MAX_ID)], session: Session = Depends(get_session)
) -> PlayerRatingDetailOut:
    name = events.player_names(session, [player_id]).get(player_id)
    if name is None:
        raise HTTPException(status_code=404, detail="Player not found")
    stored = session.scalars(
        select(PlayerRating).where(PlayerRating.player_id == player_id)
    ).first()
    seasons = session.scalars(
        select(PlayerSeasonRating)
        .where(PlayerSeasonRating.player_id == player_id)
        .order_by(PlayerSeasonRating.season.desc())
    ).all()
    if stored is None:
        return PlayerRatingDetailOut(
            player_id=player_id, name=name, rating=None, provisional=None, rank=None,
            peak=None, peak_season=None, seconds=0, seasons=[],
        )  # fmt: skip
    rank = None
    latest = session.scalar(select(func.max(PlayerSeasonRating.season)))
    if (
        latest is not None
        and not stored.provisional
        and stored.last_season in (latest, _previous(latest))
    ):
        ahead = session.scalar(
            select(func.count())
            .select_from(PlayerRating)
            .where(
                _current_players(latest),
                PlayerRating.provisional.is_(False),
                PlayerRating.rating > stored.rating,
            )
        )
        rank = (ahead or 0) + 1
    eras = events.team_eras(session)
    return PlayerRatingDetailOut(
        player_id=player_id,
        name=name,
        rating=_whole(stored.rating),
        provisional=stored.provisional,
        rank=rank,
        peak=None if stored.peak_rating is None else _whole(stored.peak_rating),
        peak_season=stored.peak_season,
        seconds=stored.seconds_seen,
        seasons=[
            PlayerSeasonRatingOut(
                season=s.season,
                team_id=s.team_id,
                team_abbreviation=eras.of(s.team_id, s.season).abbreviation,
                end_rating=_whole(s.end_rating),
                peak_rating=_whole(s.peak_rating),
                seconds=s.seconds,
                provisional=s.provisional,
            )
            for s in seasons
        ],
    )


@router.get("/teams", response_model=TeamRatingsOut)
def list_teams(
    season: Annotated[str | None, Query(pattern=SEASON_PATTERN)] = None,
    session: Session = Depends(get_session),
) -> TeamRatingsOut:
    seasons = _team_seasons(session)
    if season is not None and season not in seasons:
        raise HTTPException(status_code=422, detail="Unknown season")
    if season is None:
        if not seasons:
            return TeamRatingsOut(season=None, items=[])
        season = seasons[-1]
    rows = session.execute(
        select(
            func.rank().over(order_by=TeamSeasonRating.rating.desc()).label("rank"),
            TeamSeasonRating.team_id,
            TeamSeasonRating.rating,
            TeamSeasonRating.games,
        )
        .where(TeamSeasonRating.season == season)
        .order_by(TeamSeasonRating.rating.desc(), TeamSeasonRating.team_id)
    ).all()
    eras = events.team_eras(session)
    return TeamRatingsOut(
        season=season,
        items=[
            TeamRatingRowOut(
                rank=row.rank,
                team_id=row.team_id,
                name=eras.of(row.team_id, season).name,
                abbreviation=eras.of(row.team_id, season).abbreviation,
                rating=_whole(row.rating),
                games=row.games,
            )
            for row in rows
        ],
    )


@router.get("/method", response_model=MethodOut)
def get_method() -> MethodOut:
    """The rating's published method: its inputs, the fitted constants (read
    at call time from `app.ratings.params`), the windows they were fitted and
    reported on, and the report window's scores against elo-mov-1. All served
    from constants.py, none typed here."""
    params = params_module.DEFAULT_PARAMS
    fit = scores = None
    if params_module.FITTED:
        constants = importlib.import_module("app.ratings.constants")
        fit = FitOut(
            fit_window=list(constants.FIT_WINDOW),
            validation_window=list(constants.VALIDATION_WINDOW),
            report_window=list(constants.REPORT_WINDOW),
            fitted_on=constants.FITTED_ON,
            dataset_downloaded=constants.DATASET_DOWNLOADED,
            plus_minus_weight=constants.PM_WEIGHT,
        )
        scores = getattr(constants, "REPORT_SCORES", None)
    body = {field.name: getattr(params, field.name) for field in dataclasses.fields(params)}
    body["weights"] = dict(params.weights)
    return MethodOut(
        version=METHOD_VERSION,
        fitted=params_module.FITTED,
        inputs=INPUTS,
        params=ParamsOut(**body),
        fit=fit,
        scores=scores,
    )
