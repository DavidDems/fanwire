"""predictions/ request and response models: the API contract (PREDICTIONS-001).

Names that would collide with events' components (LeaderBoardOut, RecordOut,
GameOut) are prefixed, so FastAPI never renames either side with a module path.
Probabilities, community shares and accuracy are floats rounded to 4 decimal
places here, at the boundary: the database's numeric(5,4) arrives as Decimal,
which Pydantic v2 would otherwise serialize as a JSON string.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field

from app.events.schemas import TeamRefOut
from app.users.schemas import AvatarInnerColor, AvatarOuterColor

Side = Literal["home", "away"]
PickStatus = Literal["open", "won", "lost", "void"]
GameState = Literal["open", "locked", "settled", "void"]


def _round4(value: float) -> float:
    return round(value, 4)


Ratio = Annotated[float, AfterValidator(_round4)]
Share = Annotated[float, Field(ge=0, le=1), AfterValidator(_round4)]


class PickIn(BaseModel):
    side: Side


class PickOut(BaseModel):
    id: int
    nba_game_id: int
    season: str
    game_date: date
    side: Side
    picked_team_id: int
    points_if_correct: int
    model_prob: Ratio | None
    status: PickStatus
    created_at: datetime
    updated_at: datetime
    settled_at: datetime | None


class OurPredictionOut(BaseModel):
    model_key: str
    home_win_prob: Ratio
    expected_margin: float
    computed_at: datetime


class PickPointsOut(BaseModel):
    home: int
    away: int


class CommunitySplitOut(BaseModel):
    home_share: Share
    away_share: Share
    picks: int


class PredictionGameOut(BaseModel):
    nba_game_id: int
    season: str
    lock_at: datetime
    state: GameState
    our_prediction: OurPredictionOut | None
    points_if_correct: PickPointsOut
    my_pick: PickOut | None
    community: CommunitySplitOut | None


class PredictionGamesOut(BaseModel):
    games: list[PredictionGameOut]


class MyPickOut(BaseModel):
    id: int
    nba_game_id: int
    season: str
    game_date: date
    lock_at: datetime
    side: Side
    picked_team: TeamRefOut | None
    opponent: TeamRefOut | None
    points_if_correct: int
    model_prob: Ratio | None
    status: PickStatus
    settled_at: datetime | None


class MyPicksOut(BaseModel):
    picks: list[MyPickOut]
    next_before_id: int | None


class VsModelOut(BaseModel):
    # Both records over the same picks: those made while we had a prediction.
    won: int
    lost: int
    model_won: int
    model_lost: int


class PickRecordOut(BaseModel):
    won: int
    lost: int
    voided: int
    points: int
    accuracy: Ratio | None
    vs_model: VsModelOut


class PredictionBoardUserOut(BaseModel):
    id: int
    username: str
    profile_picture_key: str | None
    avatar_inner_color: AvatarInnerColor | None
    avatar_outer_color: AvatarOuterColor | None


class PredictionBoardEntryOut(BaseModel):
    rank: int
    user: PredictionBoardUserOut
    points: int
    won: int
    lost: int
    accuracy: Ratio | None
    # Our prediction's record on the same picks; null on the points board.
    model_won: int | None
    model_lost: int | None


class PredictionBoardMeOut(BaseModel):
    rank: int | None
    user: PredictionBoardUserOut
    points: int
    won: int
    lost: int
    accuracy: Ratio | None
    model_won: int | None
    model_lost: int | None


class PredictionModelRowOut(BaseModel):
    model_key: str
    name: str
    points: int
    won: int
    lost: int
    accuracy: Ratio | None


class PredictionBoardOut(BaseModel):
    entries: list[PredictionBoardEntryOut]
    me: PredictionBoardMeOut | None
    model_row: PredictionModelRowOut | None
    # An opaque keyset cursor (the last row's full sort key), not a rank.
    next_before_rank: str | None


class CalibrationBinOut(BaseModel):
    low: float
    high: float
    n: int
    mean_forecast: float
    observed: float


class BacktestOut(BaseModel):
    first_season: str
    last_season: str
    games: int
    accuracy: Ratio
    brier: float
    log_loss: float
    calibration: list[CalibrationBinOut]
    ran_at: datetime


class LiveRecordOut(BaseModel):
    since: datetime | None
    games: int
    # Games whose favourite won, a 0.5 forecast counting as half.
    won: float
    accuracy: Ratio | None
    brier: float | None
    calibration: list[CalibrationBinOut]
    # True under 100 games (ADR 0039 item 4).
    small_sample: bool


class SeasonRecordOut(BaseModel):
    """The live record of one season alone (ADR 0059)."""

    season: str
    games: int
    # Games whose favourite won, a 0.5 forecast counting as half.
    won: float
    accuracy: Ratio | None
    calibration: list[CalibrationBinOut]
    # True under 100 games (ADR 0039 item 4).
    small_sample: bool


class PredictionModelOut(BaseModel):
    key: str | None
    name: str | None
    description: str | None
    # False when the margin formula could not be confirmed (ADR 0040 item 8).
    mov_formula_verified: bool | None
    backtest: BacktestOut | None
    live: LiveRecordOut | None
    # The newest season with any prediction; null before the first one.
    this_season: SeasonRecordOut | None


class TeamRatingOut(BaseModel):
    team_id: int
    # The featured model's latest rating_after in the season, rounded.
    rating: int


class SeasonRatingsOut(BaseModel):
    # Null when no model is featured; teams is then empty.
    model_key: str | None
    season: str
    teams: list[TeamRatingOut]
