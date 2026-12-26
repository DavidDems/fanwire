"""predictions/ business logic: the tip-off lock, pick writes, the reads and
account removal.

Games are read only through app.events.service (game_outcomes,
season_schedule and their dataclasses), never app.events.models, and users
only through app.users.service (the connection rule). Every lock is against
the database clock: the statements compare now() with the lock, or a read
takes one SELECT now(), never a Python datetime, and never CURRENT_TIMESTAMP.
Each read issues a fixed number of statements, whatever the number of rows.
"""

from __future__ import annotations

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Literal

from sqlalchemy import RowMapping, and_, delete, func, not_, or_, select, text
from sqlalchemy.orm import Session

from app.events.schemas import TeamRefOut
from app.events.service import (
    EASTERN,
    FINAL,
    FinalOutcome,
    GameOutcome,
    ScheduledOutcome,
    ScheduleGame,
    TeamRef,
    UpcomingGame,
    eastern_instant,
    game_outcomes,
)
from app.predictions.models import LedgerEntry, ModelPrediction, ModelVersion, Pick
from app.predictions.schemas import (
    CommunitySplitOut,
    GameState,
    MyPickOut,
    MyPicksOut,
    OurPredictionOut,
    PickOut,
    PickPointsOut,
    PickRecordOut,
    PredictionGameOut,
    VsModelOut,
)
from app.predictions.scoring import SCORING_RULE
from app.users.service import inactive_user_ids

_ONE = Decimal(1)


def lock_at(game: GameOutcome | UpcomingGame | ScheduleGame) -> datetime:
    """When picks on `game` lock: its starts_at, an aware UTC instant (a
    ScheduleGame's, which carries none, from its stored date the same way).

    For a time-TBD game that is 00:00 US Eastern on its date, which
    EVENTS-023 already made its starts_at. Locking a TBD game at the start
    of its day is ADR 0039 item 2's rule, deliberately early: do not
    "fix" it to a later guess of the tip-off.
    """
    if isinstance(game, ScheduleGame):
        return eastern_instant(game.date)
    return game.starts_at


def _featured_prediction(session: Session, nba_game_id: int) -> tuple[int, Decimal] | None:
    """The featured model's non-void prediction for the game, as (id,
    home_win_prob), or None. One statement."""
    row = session.execute(
        select(ModelPrediction.id, ModelPrediction.home_win_prob)
        .join(ModelVersion, ModelVersion.id == ModelPrediction.model_id)
        .where(
            ModelVersion.featured,
            ModelPrediction.nba_game_id == nba_game_id,
            ModelPrediction.status != "void",
        )
    ).one_or_none()
    return None if row is None else (row.id, row.home_win_prob)


# The pick write and its lock in one statement (ADR 0039 item 2). The
# ON CONFLICT predicate is how Postgres infers the partial unique index
# ux_picks_user_game_live, so a void pick never blocks a new one. The two
# nullable parameters are cast: an untyped NULL in a SELECT list resolves to
# text. updated_at is set here and nowhere else (the limiter counts it).
_WRITE_PICK = text(
    "INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side, picked_team_id, "
    "model_prediction_id, model_prob, points_if_correct, status, created_at, updated_at) "
    "SELECT :user_id, :nba_game_id, :season, :game_date, :side, :team_id, "
    "CAST(:prediction_id AS bigint), CAST(:model_prob AS numeric(5,4)), :points, 'open', "
    "now(), now() "
    "WHERE now() < :lock_at "
    "ON CONFLICT (user_id, nba_game_id) WHERE status <> 'void' "
    "DO UPDATE SET picked_side = EXCLUDED.picked_side, "
    "picked_team_id = EXCLUDED.picked_team_id, "
    "model_prediction_id = EXCLUDED.model_prediction_id, "
    "model_prob = EXCLUDED.model_prob, "
    "points_if_correct = EXCLUDED.points_if_correct, updated_at = now() "
    "WHERE picks.status = 'open' AND now() < :lock_at "
    "RETURNING picks.*"
)


def write_pick(
    session: Session, *, user_id: int, game: ScheduledOutcome, side: str, team_id: int
) -> RowMapping | None:
    """Insert or change the caller's open pick on `game` while now() is
    before its lock; the written row, or None when the lock has passed or
    the pick is already settled. The caller commits.

    The model's probability for the picked side is the featured prediction
    in force now (ADR 0038), and fixes the pick's points.
    """
    lock = lock_at(game)
    prediction = _featured_prediction(session, game.nba_game_id)
    if prediction is None:
        prediction_id, model_prob = None, None
    else:
        prediction_id, home_win_prob = prediction
        model_prob = home_win_prob if side == "home" else _ONE - home_win_prob
    return (
        session.execute(
            _WRITE_PICK,
            {
                "user_id": user_id,
                "nba_game_id": game.nba_game_id,
                "season": game.season,
                "game_date": lock.astimezone(EASTERN).date(),
                "side": side,
                "team_id": team_id,
                "prediction_id": prediction_id,
                "model_prob": model_prob,
                "points": SCORING_RULE.points_if_correct(model_prob),
                "lock_at": lock,
            },
        )
        .mappings()
        .one_or_none()
    )


_DELETE_OPEN_PICK = text(
    "DELETE FROM picks WHERE user_id = :user_id AND nba_game_id = :nba_game_id "
    "AND status = 'open' AND now() < :lock_at RETURNING id"
)
_IS_LOCKED = text("SELECT now() >= :lock_at")


def withdraw_pick(session: Session, *, user_id: int, game: GameOutcome) -> bool:
    """Hard-delete the caller's open pick on `game` while now() is before
    its lock. False when nothing was deleted because the lock has passed;
    True otherwise, including when there was no open pick (the end state is
    the one asked for). The caller commits.

    The second statement only runs when nothing was deleted; a race between
    the two can only flip the answer for a no-op.
    """
    lock = lock_at(game)
    deleted = session.execute(
        _DELETE_OPEN_PICK,
        {"user_id": user_id, "nba_game_id": game.nba_game_id, "lock_at": lock},
    ).first()
    if deleted is not None:
        return True
    return not session.execute(_IS_LOCKED, {"lock_at": lock}).scalar_one()


def remove_account_predictions(session: Session, user_id: int) -> None:
    """Delete the account's ledger rows, then its picks; the caller commits.

    Ledger rows always belong to their pick's owner, so deleting by user_id
    covers every row that points at the account's picks. model_predictions
    rows are not the account's and stay.
    """
    session.execute(delete(LedgerEntry).where(LedgerEntry.user_id == user_id))
    session.execute(delete(Pick).where(Pick.user_id == user_id))


# ------------------------------------------------------------- reads (PREDICTIONS-005)
#
# Open picks are hidden from everyone but their owner until the lock (ADR
# 0040 item 4): only my_pick, /me/picks and the community split after the
# lock read one. The record and the boards count won and lost picks only.

#: The statuses a record and a board count as a decided pick.
DECIDED = ("won", "lost")
#: Made while we had a prediction, so there is one to compare it with.
HAS_PREDICTION = Pick.model_prob.is_not(None)
#: The model was on the picked side: rated above one half, or the home side
#: at exactly one half (the ghost row's rule, boards._model_row).
_MODEL_AGREED = or_(
    Pick.model_prob > Decimal("0.5"),
    and_(Pick.model_prob == Decimal("0.5"), Pick.picked_side == "home"),
)
#: The model was right about the pick's game: with the user on a won pick,
#: against them on a lost one. Not true with no prediction.
MODEL_WON = or_(
    and_(Pick.status == "won", _MODEL_AGREED),
    and_(Pick.status == "lost", not_(_MODEL_AGREED)),
)
MY_PICKS_PAGE_SIZE = 25

PickState = Literal["open", "settled"]


def database_now(session: Session) -> datetime:
    """The database clock, read once per request: every state a read
    shows follows the same clock the lock does."""
    now: datetime = session.execute(text("SELECT now()")).scalar_one()
    return now


def accuracy(won: int, lost: int) -> float | None:
    """won / (won + lost), or None with neither."""
    decided = won + lost
    return None if decided == 0 else won / decided


def pick_out(row: RowMapping) -> PickOut:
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


@dataclass(frozen=True)
class GameToRead:
    """A game the reads show (both teams decided): what its view needs."""

    nba_game_id: int
    season: str
    lock_at: datetime
    final: bool


def schedule_game_to_read(season: str, game: ScheduleGame) -> GameToRead | None:
    """A game of `season`'s schedule, or None while a team is undecided."""
    if game.home_team is None or game.away_team is None:
        return None
    return GameToRead(game.nba_game_id, season, lock_at(game), game.status == FINAL)


def outcome_to_read(outcome: GameOutcome) -> GameToRead | None:
    """A game_outcomes game, or None while a team is undecided."""
    if outcome.home_team is None or outcome.away_team is None:
        return None
    final = isinstance(outcome, FinalOutcome)
    return GameToRead(outcome.nba_game_id, outcome.season, lock_at(outcome), final)


@dataclass(frozen=True)
class _Prediction:
    model_key: str
    home_win_prob: Decimal
    expected_margin: Decimal
    computed_at: datetime


def _featured_predictions(session: Session, ids: Collection[int]) -> dict[int, _Prediction]:
    """The featured model's non-void prediction per game. One statement."""
    rows = session.execute(
        select(
            ModelPrediction.nba_game_id,
            ModelVersion.key,
            ModelPrediction.home_win_prob,
            ModelPrediction.expected_margin,
            ModelPrediction.computed_at,
        )
        .join(ModelVersion, ModelVersion.id == ModelPrediction.model_id)
        .where(
            ModelVersion.featured,
            ModelPrediction.nba_game_id.in_(ids),
            ModelPrediction.status != "void",
        )
    )
    return {game: _Prediction(key, p, margin, at) for game, key, p, margin, at in rows}


def _live_picks(session: Session, user_id: int, ids: Collection[int]) -> dict[int, RowMapping]:
    """The user's non-void pick per game. One statement."""
    rows = session.execute(
        select(Pick.__table__).where(
            Pick.user_id == user_id, Pick.nba_game_id.in_(ids), Pick.status != "void"
        )
    ).mappings()
    return {row["nba_game_id"]: row for row in rows}


def _community(session: Session, ids: Collection[int]) -> dict[int, CommunitySplitOut]:
    """The split of each game's non-void picks by active users, for the
    games with at least one. Two statements: the deactivated accounts, then
    the counts."""
    inactive = inactive_user_ids(session)
    rows = session.execute(
        select(Pick.nba_game_id, func.count().filter(Pick.picked_side == "home"), func.count())
        .where(Pick.nba_game_id.in_(ids), Pick.status != "void", Pick.user_id.not_in(inactive))
        .group_by(Pick.nba_game_id)
    )
    return {
        game: CommunitySplitOut(home_share=home / picks, away_share=1 - home / picks, picks=picks)
        for game, home, picks in rows
    }


def _state(game: GameToRead, now: datetime, void_after: timedelta) -> GameState:
    if game.final:
        return "settled"
    if now < game.lock_at:
        return "open"
    return "locked" if now < game.lock_at + void_after else "void"


def _points_if_correct(prediction: _Prediction | None) -> PickPointsOut:
    if prediction is None:
        points = SCORING_RULE.points_if_correct(None)
        return PickPointsOut(home=points, away=points)
    p = prediction.home_win_prob
    return PickPointsOut(
        home=SCORING_RULE.points_if_correct(p), away=SCORING_RULE.points_if_correct(_ONE - p)
    )


def _our_prediction(prediction: _Prediction | None) -> OurPredictionOut | None:
    if prediction is None:
        return None
    return OurPredictionOut(
        model_key=prediction.model_key,
        home_win_prob=float(prediction.home_win_prob),
        expected_margin=float(prediction.expected_margin),
        computed_at=prediction.computed_at,
    )


def read_games(
    session: Session,
    games: Sequence[GameToRead],
    *,
    caller_id: int | None,
    void_after: timedelta,
) -> list[PredictionGameOut]:
    """Each game's view, in the given order: its state against the database
    clock (open before the lock, locked until `void_after` past it, then
    void; settled when final), the featured prediction and the points it
    sets, the caller's non-void pick (none for a guest) and, from the lock
    on, the community split.

    A fixed number of statements whatever the number of games: the clock,
    the predictions, the caller's picks (signed in only), then the
    deactivated accounts and the counts (when a game is past its lock).
    """
    now = database_now(session)
    ids = [game.nba_game_id for game in games]
    predictions = _featured_predictions(session, ids) if ids else {}
    mine = _live_picks(session, caller_id, ids) if ids and caller_id is not None else {}
    past_lock = [game.nba_game_id for game in games if now >= game.lock_at]
    community = _community(session, past_lock) if past_lock else {}
    views = []
    for game in games:
        prediction = predictions.get(game.nba_game_id)
        pick = mine.get(game.nba_game_id)
        views.append(
            PredictionGameOut(
                nba_game_id=game.nba_game_id,
                season=game.season,
                lock_at=game.lock_at,
                state=_state(game, now, void_after),
                our_prediction=_our_prediction(prediction),
                points_if_correct=_points_if_correct(prediction),
                my_pick=None if pick is None else pick_out(pick),
                community=community.get(game.nba_game_id),
            )
        )
    return views


def _gone_game_lock(game_date: date) -> datetime:
    """The lock of a pick whose game game_outcomes no longer knows: 00:00
    US Eastern on its game_date, the time-TBD rule."""
    return datetime.combine(game_date, time(0), EASTERN).astimezone(UTC)


def _my_pick_out(row: RowMapping, outcome: GameOutcome | None) -> MyPickOut:
    picked = opponent = None
    if outcome is None:
        lock = _gone_game_lock(row["game_date"])
    else:
        lock = lock_at(outcome)
        home, away = outcome.home_team, outcome.away_team
        picked, opponent = (home, away) if row["picked_side"] == "home" else (away, home)
    model_prob = row["model_prob"]
    return MyPickOut(
        id=row["id"],
        nba_game_id=row["nba_game_id"],
        season=row["season"],
        game_date=row["game_date"],
        lock_at=lock,
        side=row["picked_side"],
        picked_team=None if picked is None else TeamRefOut.model_validate(picked),
        opponent=None if opponent is None else TeamRefOut.model_validate(opponent),
        points_if_correct=row["points_if_correct"],
        model_prob=None if model_prob is None else float(model_prob),
        status=row["status"],
        settled_at=row["settled_at"],
    )


def my_picks(
    session: Session,
    user_id: int,
    *,
    season: str | None,
    state: PickState | None,
    before_id: int | None,
) -> MyPicksOut:
    """The user's picks of any status, newest id first, MY_PICKS_PAGE_SIZE
    a page. state "open" is status open, "settled" won, lost or void;
    before_id keeps ids below it. One statement, then game_outcomes' two."""
    query = select(Pick.__table__).where(Pick.user_id == user_id)
    if season is not None:
        query = query.where(Pick.season == season)
    if state == "open":
        query = query.where(Pick.status == "open")
    elif state == "settled":
        query = query.where(Pick.status != "open")
    if before_id is not None:
        query = query.where(Pick.id < before_id)
    rows = (
        session.execute(query.order_by(Pick.id.desc()).limit(MY_PICKS_PAGE_SIZE + 1))
        .mappings()
        .all()
    )
    page = rows[:MY_PICKS_PAGE_SIZE]
    outcomes = game_outcomes(session, {row["nba_game_id"] for row in page})
    return MyPicksOut(
        picks=[_my_pick_out(row, outcomes.get(row["nba_game_id"])) for row in page],
        next_before_id=page[-1]["id"] if len(rows) > MY_PICKS_PAGE_SIZE else None,
    )


def pick_record(session: Session, user_id: int, season: str | None) -> PickRecordOut:
    """The user's settled picks, in every season or one: won, lost and void
    counts, the ledger's points, accuracy, and their record beside the
    model's over the picks made while we had a prediction. Two statements."""
    won, lost = Pick.status == "won", Pick.status == "lost"
    picks = select(
        func.count().filter(won),
        func.count().filter(lost),
        func.count().filter(Pick.status == "void"),
        func.count().filter(won, HAS_PREDICTION),
        func.count().filter(lost, HAS_PREDICTION),
        func.count().filter(MODEL_WON),
    ).where(Pick.user_id == user_id, Pick.status != "open")
    points = select(func.coalesce(func.sum(LedgerEntry.delta), 0)).where(
        LedgerEntry.user_id == user_id
    )
    if season is not None:
        picks = picks.where(Pick.season == season)
        points = points.where(LedgerEntry.season == season)
    won_n, lost_n, void_n, won_vs, lost_vs, model_won = session.execute(picks).one()
    return PickRecordOut(
        won=won_n,
        lost=lost_n,
        voided=void_n,
        points=session.execute(points).scalar_one(),
        accuracy=accuracy(won_n, lost_n),
        vs_model=VsModelOut(
            won=won_vs,
            lost=lost_vs,
            model_won=model_won,
            model_lost=won_vs + lost_vs - model_won,
        ),
    )


# ------------------------------------------------------- shared picks (POSTS-011)
#
# The only two functions posts/ and feed/ call: posts/ checks a pick link
# with validate_pick_link, and feed/ previews a page's pick links with one
# pick_previews call. Neither reads a posts/ or users/ table.


class PickLinkError(Exception):
    """A pick a post may not link to."""


class PickNotFoundError(PickLinkError):
    """No pick has the id."""


class PickNotYoursError(PickLinkError):
    """The pick belongs to another user."""


class PickVoidError(PickLinkError):
    """The pick is void."""


def validate_pick_link(session: Session, pick_id: int, author_id: int) -> None:
    """Pass when the pick is the author's own and not void (open, won or
    lost); raise a PickLinkError otherwise. One statement."""
    row = session.execute(select(Pick.user_id, Pick.status).where(Pick.id == pick_id)).one_or_none()
    if row is None:
        raise PickNotFoundError
    if row.user_id != author_id:
        raise PickNotYoursError
    if row.status == "void":
        raise PickVoidError


@dataclass(frozen=True)
class PickPreview:
    """A shared pick as a post shows it, read live: its game, side, value
    and state. A team is None when events/ knows none for the game."""

    pick_id: int
    user_id: int
    nba_game_id: int
    season: str
    game_date: date
    picked_side: str
    picked_team_id: int
    home_team: TeamRef | None
    away_team: TeamRef | None
    points_if_correct: int
    status: str


def pick_previews(session: Session, pick_ids: Collection[int]) -> dict[int, PickPreview]:
    """Previews keyed by pick id; missing ids are absent. One picks query
    plus game_outcomes' own fixed count, whatever the number of ids, none
    for none."""
    if not pick_ids:
        return {}
    picks = session.execute(
        select(
            Pick.id,
            Pick.user_id,
            Pick.nba_game_id,
            Pick.season,
            Pick.game_date,
            Pick.picked_side,
            Pick.picked_team_id,
            Pick.points_if_correct,
            Pick.status,
        ).where(Pick.id.in_(pick_ids))
    ).all()
    outcomes = game_outcomes(session, {pick.nba_game_id for pick in picks})
    previews: dict[int, PickPreview] = {}
    for pick in picks:
        outcome = outcomes.get(pick.nba_game_id)
        previews[pick.id] = PickPreview(
            pick_id=pick.id,
            user_id=pick.user_id,
            nba_game_id=pick.nba_game_id,
            season=pick.season,
            game_date=pick.game_date,
            picked_side=pick.picked_side,
            picked_team_id=pick.picked_team_id,
            home_team=None if outcome is None else outcome.home_team,
            away_team=None if outcome is None else outcome.away_team,
            points_if_correct=pick.points_if_correct,
            status=pick.status,
        )
    return previews
