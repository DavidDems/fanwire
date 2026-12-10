"""Each team's Elo in one season (FRONTEND-080):
GET /predictions/seasons/{season}/ratings.

For the featured model (the one GET /predictions/model reports), a team's
rating is the rating_after of its latest team_ratings row in the season, by
game_date then nba_game_id, rounded to a whole number. Two statements
whatever the number of teams: the featured model, then one DISTINCT ON over
its rows in the season.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.predictions.models import ModelVersion, TeamRating
from app.predictions.schemas import SeasonRatingsOut, TeamRatingOut


def season_ratings(session: Session, season: str) -> SeasonRatingsOut:
    """The featured model's latest rating per team in `season`; no teams and
    a null key when no model is featured."""
    featured = session.execute(
        select(ModelVersion.id, ModelVersion.key).where(ModelVersion.featured)
    ).one_or_none()
    if featured is None:
        return SeasonRatingsOut(model_key=None, season=season, teams=[])
    model_id, key = featured
    rows = session.execute(
        select(TeamRating.team_id, TeamRating.rating_after)
        .where(TeamRating.model_id == model_id, TeamRating.season == season)
        .ext(distinct_on(TeamRating.team_id))
        .order_by(
            TeamRating.team_id,
            TeamRating.game_date.desc(),
            TeamRating.nba_game_id.desc(),
        )
    )
    return SeasonRatingsOut(
        model_key=key,
        season=season,
        teams=[TeamRatingOut(team_id=team_id, rating=round(after)) for team_id, after in rows],
    )
