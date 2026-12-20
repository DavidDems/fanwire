"""The three tables the Fanwire Rating is stored in (RATINGS-003).

They hold the latest replay's result, rewritten when it changes
(`app.ratings.service.refresh_ratings`). There is no per-game history table:
add one when a page needs it. The `player_id` and `team_id` columns are
foreign keys to `events`' tables (the schema's, not a Python import of them).
"""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

# Ratings are stored to two places, as `team_ratings.rating_after` is.
RATING = Numeric(7, 2)


class PlayerRating(Base):
    """One row per rated player: the rating after his last game, whether it is
    still provisional, the seconds he has been seen for, his last game and
    season, and his best season-end-or-in-season peak from 1981-82 (null for a
    player who only played the two burn-in seasons)."""

    __tablename__ = "player_ratings"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    player_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("players.id", ondelete="CASCADE"), nullable=False, unique=True
    )
    rating: Mapped[Decimal] = mapped_column(RATING, nullable=False)
    provisional: Mapped[bool] = mapped_column(Boolean, nullable=False)
    seconds_seen: Mapped[int] = mapped_column(Integer, nullable=False)
    last_nba_game_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    last_season: Mapped[str] = mapped_column(Text, nullable=False)
    peak_rating: Mapped[Decimal | None] = mapped_column(RATING, nullable=True)
    peak_season: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (Index("ix_player_ratings_peak_rating", "peak_rating"),)


class PlayerSeasonRating(Base):
    """A player's season: the team of his last game that season, his rating
    after it, his peak within it and the seconds he played."""

    __tablename__ = "player_season_ratings"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    player_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("players.id", ondelete="CASCADE"), nullable=False
    )
    season: Mapped[str] = mapped_column(Text, nullable=False)
    team_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("teams.id"), nullable=False)
    end_rating: Mapped[Decimal] = mapped_column(RATING, nullable=False)
    peak_rating: Mapped[Decimal] = mapped_column(RATING, nullable=False)
    seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    provisional: Mapped[bool] = mapped_column(Boolean, nullable=False)

    __table_args__ = (
        UniqueConstraint("player_id", "season", name="uq_player_season_ratings_player_season"),
        # The ratings page and leaders: a season's players by rating.
        Index("ix_player_season_ratings_season_end_rating", "season", "end_rating"),
    )


class TeamSeasonRating(Base):
    """A team's season: its rating after its last game and the games played."""

    __tablename__ = "team_season_ratings"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    team_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("teams.id"), nullable=False)
    season: Mapped[str] = mapped_column(Text, nullable=False)
    rating: Mapped[Decimal] = mapped_column(RATING, nullable=False)
    games: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (
        UniqueConstraint("team_id", "season", name="uq_team_season_ratings_team_season"),
        Index("ix_team_season_ratings_season_rating", "season", "rating"),
    )
