"""Response shapes of the public /ratings routes (RATINGS-004). Ratings are
whole numbers on the wire; they are stored to two places."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

Scope = Literal["current", "season", "all-time"]


class PlayerRatingRowOut(BaseModel):
    rank: int
    player_id: int
    name: str
    rating: int
    team_id: int
    team_abbreviation: str
    season: str
    seconds: int
    provisional: bool


class PlayerRatingsOut(BaseModel):
    scope: Scope
    season: str | None
    total: int
    items: list[PlayerRatingRowOut]


class PlayerSeasonRatingOut(BaseModel):
    season: str
    team_id: int
    team_abbreviation: str
    end_rating: int
    peak_rating: int
    seconds: int
    provisional: bool


class PlayerRatingDetailOut(BaseModel):
    player_id: int
    name: str
    rating: int | None
    provisional: bool | None
    rank: int | None
    peak: int | None
    peak_season: str | None
    seconds: int
    seasons: list[PlayerSeasonRatingOut]


class TeamRatingRowOut(BaseModel):
    rank: int
    team_id: int
    name: str
    abbreviation: str
    rating: int
    games: int


class TeamRatingsOut(BaseModel):
    season: str | None
    items: list[TeamRatingRowOut]


class FitOut(BaseModel):
    fit_window: list[str]
    validation_window: list[str]
    report_window: list[str]
    fitted_on: str
    dataset_downloaded: str
    plus_minus_weight: float


class ParamsOut(BaseModel):
    weights: dict[str, float]
    k: float
    home_edge: float
    r0: float
    carryover: float
    uncertainty_b: float
    uncertainty_h: float
    provisional_seconds: int
    margin_cap: float | None
    spread_rescale: bool
    projection_games: int
    anchor: float
    deviation_scale: float
    reliability_minutes: float
    forecast_temperature: float


class MethodOut(BaseModel):
    version: int
    fitted: bool
    inputs: list[str]
    params: ParamsOut
    fit: FitOut | None
    scores: dict[str, object] | None
