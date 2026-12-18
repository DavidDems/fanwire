"""Settlement: open picks and predictions decided from the stored results.

The CLI does, in this order (PREDICTIONS-004):

    with locked(session):
        result = run(session)
        session.commit()
    publish(result, bus)

The batch caller keeps the lock through publish and the model hook.

`run` decides each in-scope pick and prediction from what the loader stored,
read only through app.events.service.game_outcomes (the connection rule),
reconciles the points ledger, and is safe to rerun: a second run finds
nothing to change. It takes no lock, does not commit and publishes nothing.
Every timestamp it writes is the database's now(), never a Python clock, and
it never writes picks.updated_at (the pick limiter counts it).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import Any, Final, Literal

from sqlalchemy import Row, and_, or_, select, text
from sqlalchemy.orm import Session as Session  # noqa: PLC0414 -- batch hook session type

from app.dependencies import get_settings
from app.eventbus import PostEventBus
from app.events.service import EASTERN, FinalOutcome, GameOutcome, game_outcomes
from app.predictions.models import ModelPrediction, Pick
from app.predictions.service import lock_at

logger = logging.getLogger(__name__)

#: Session-level advisory lock key (after app.migrate's ..._001 and
#: app.events.load_handler's ..._002; tests/test_lock_keys.py pins them apart).
PREDICTIONS_LOCK_KEY = 8_315_402_771_010
PICKS_SETTLED = "PicksSettled"
#: Settled picks and final predictions are re-checked this many US Eastern
#: days back; an older correction needs run(recheck_season=...).
RECHECK_DAYS = 14


class SettlementLocked(RuntimeError):
    """Another settlement holds PREDICTIONS_LOCK_KEY, so this one did not run."""


@contextmanager
def locked(session: Session) -> Iterator[None]:
    """Hold PREDICTIONS_LOCK_KEY for the block, on a connection of its own
    from session.get_bind(), so the lock spans the caller's commits. A
    session-level lock: released explicitly, and by the connection closing
    if the process dies first (app.events.load_handler's _load_lock).

    Raises SettlementLocked at entry, before the block runs, when the lock
    is held elsewhere.
    """
    # .engine: a session bound to a Connection still gets a connection of its own.
    with session.get_bind().engine.connect() as conn:
        acquired = conn.execute(
            text("SELECT pg_try_advisory_lock(:key)"), {"key": PREDICTIONS_LOCK_KEY}
        ).scalar_one()
        if not acquired:
            raise SettlementLocked(
                f"a settlement is already running (advisory lock {PREDICTIONS_LOCK_KEY} "
                "is held); this one did not run"
            )
        try:
            yield
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(:key)"), {"key": PREDICTIONS_LOCK_KEY})


@dataclass(frozen=True)
class UserSettlement:
    """One user's changed picks for one game day in a run: PicksSettled's detail."""

    user_id: int
    season: str
    game_day: date
    won: int
    lost: int
    voided: int
    points: int
    voided_nba_game_ids: tuple[int, ...]


@dataclass(frozen=True)
class SettlementResult:
    picks_won: int
    picks_lost: int
    picks_voided: int
    picks_corrected: int
    ledger_entries: int
    predictions_final: int
    predictions_void: int
    users: tuple[UserSettlement, ...]


#: A game not final by its void window, or absent from game_outcomes.
_VOID: Final = "void"
#: What a run knows about one game: its final, void, or nothing yet (None).
_Decision = FinalOutcome | Literal["void"] | None


def _decide(outcome: GameOutcome | None, now: datetime, void_after: timedelta) -> _Decision:
    if isinstance(outcome, FinalOutcome):
        return outcome
    if outcome is None:
        return _VOID
    return _VOID if now >= lock_at(outcome) + void_after else None


def _pick_status(pick: Row[Any], decision: _Decision) -> str:
    """The pick's status after this run's decision (its current one when
    nothing changes). A final decides any in-scope pick; a void decision
    only an open one, so a settled pick whose game is now absent or
    scheduled stays as it is."""
    if isinstance(decision, FinalOutcome):
        home = pick.picked_side == "home"
        team = decision.home_team if home else decision.away_team
        if team.id != pick.picked_team_id or decision.home_score == decision.away_score:
            return "void"
        home_won = decision.home_score > decision.away_score
        return "won" if home_won == home else "lost"
    if decision == _VOID and pick.status == "open":
        return "void"
    return str(pick.status)


def _prediction_change(prediction: Row[Any], decision: _Decision) -> tuple[str, bool | None] | None:
    """(new status, home_won) for a prediction this run changes, else None.
    A final with other teams, a tie or another winner voids a final
    prediction with home_won unchanged, the one move the trigger allows."""
    if isinstance(decision, FinalOutcome):
        same_teams = (
            decision.home_team.id == prediction.home_team_id
            and decision.away_team.id == prediction.away_team_id
        )
        if not same_teams or decision.home_score == decision.away_score:
            return "void", prediction.home_won
        home_won = decision.home_score > decision.away_score
        if prediction.status == "open":
            return "final", home_won
        if prediction.home_won != home_won:
            return "void", prediction.home_won
        return None
    if decision == _VOID and prediction.status == "open":
        return "void", None
    return None


_PICK_COLUMNS = (
    Pick.id,
    Pick.user_id,
    Pick.nba_game_id,
    Pick.season,
    Pick.game_date,
    Pick.picked_side,
    Pick.picked_team_id,
    Pick.points_if_correct,
    Pick.status,
)
_PREDICTION_COLUMNS = (
    ModelPrediction.id,
    ModelPrediction.nba_game_id,
    ModelPrediction.home_team_id,
    ModelPrediction.away_team_id,
    ModelPrediction.status,
    ModelPrediction.home_won,
)


def _picks_in_scope(since: date, recheck_season: str | None) -> Any:
    rechecked = [Pick.game_date >= since]
    if recheck_season is not None:
        rechecked.append(Pick.season == recheck_season)
    return (
        select(*_PICK_COLUMNS)
        .where(or_(Pick.status == "open", and_(Pick.status.in_(("won", "lost")), or_(*rechecked))))
        .order_by(Pick.id)
    )


def _predictions_in_scope(since: date, recheck_season: str | None) -> Any:
    # A prediction's game date is the US Eastern date of its tip-off.
    since_instant = datetime.combine(since, time(0), EASTERN)
    rechecked = [ModelPrediction.tipoff_at >= since_instant]
    if recheck_season is not None:
        rechecked.append(ModelPrediction.season == recheck_season)
    return (
        select(*_PREDICTION_COLUMNS)
        .where(
            or_(
                ModelPrediction.status == "open",
                and_(ModelPrediction.status == "final", or_(*rechecked)),
            )
        )
        .order_by(ModelPrediction.id)
    )


def _changed_games(
    picks: Iterable[Row[Any]], predictions: Iterable[Row[Any]], decisions: dict[int, _Decision]
) -> set[int]:
    games = {p.nba_game_id for p in picks if _pick_status(p, decisions[p.nba_game_id]) != p.status}
    games.update(
        p.nba_game_id
        for p in predictions
        if _prediction_change(p, decisions[p.nba_game_id]) is not None
    )
    return games


_LEDGER_SUMS = text(
    "SELECT pick_id, sum(delta) AS total FROM points_ledger "
    "WHERE pick_id = ANY(CAST(:ids AS bigint[])) GROUP BY pick_id"
)
_INSERT_LEDGER = text(
    "INSERT INTO points_ledger (user_id, pick_id, delta, kind, season, game_date, created_at) "
    "SELECT p.user_id, p.id, v.delta, "
    "CASE WHEN v.delta > 0 THEN 'award' ELSE 'reversal' END, p.season, p.game_date, now() "
    "FROM unnest(CAST(:ids AS bigint[]), CAST(:deltas AS integer[])) AS v(pick_id, delta) "
    "JOIN picks p ON p.id = v.pick_id"
)
_UPDATE_PICKS = text(
    "UPDATE picks SET status = v.status, settled_at = now() "
    "FROM unnest(CAST(:ids AS bigint[]), CAST(:statuses AS text[])) AS v(id, status) "
    "WHERE picks.id = v.id"
)
_FINALIZE_PREDICTIONS = text(
    "UPDATE model_predictions SET status = 'final', home_won = v.home_won "
    "FROM unnest(CAST(:ids AS bigint[]), CAST(:home_won AS boolean[])) AS v(id, home_won) "
    "WHERE model_predictions.id = v.id"
)
# home_won is left as it is: null on an open prediction, kept on a final one.
_VOID_PREDICTIONS = text(
    "UPDATE model_predictions SET status = 'void' WHERE id = ANY(CAST(:ids AS bigint[]))"
)


def _users(
    changes: Sequence[tuple[Row[Any], str]], deltas: dict[int, int]
) -> tuple[UserSettlement, ...]:
    by_user_day: dict[tuple[int, date], list[tuple[Row[Any], str]]] = {}
    for pick, status in changes:
        by_user_day.setdefault((pick.user_id, pick.game_date), []).append((pick, status))
    return tuple(
        UserSettlement(
            user_id=user_id,
            game_day=game_day,
            season=max(pick.season for pick, _ in picks),
            won=sum(1 for _, status in picks if status == "won"),
            lost=sum(1 for _, status in picks if status == "lost"),
            voided=sum(1 for _, status in picks if status == "void"),
            points=sum(deltas.get(pick.id, 0) for pick, _ in picks),
            voided_nba_game_ids=tuple(
                sorted(pick.nba_game_id for pick, status in picks if status == "void")
            ),
        )
        for (user_id, game_day), picks in sorted(by_user_day.items())
    )


def run(session: Session, *, recheck_season: str | None = None) -> SettlementResult:
    """Decide every open pick and prediction, re-check the settled ones of
    the last RECHECK_DAYS US Eastern days (and, with recheck_season, every
    one of that season), and reconcile the ledger. No lock, no commit, no
    publish: the caller does those (module docstring).

    A fixed number of statements whatever the number of picks: the clock,
    the two scans, game_outcomes' two, the two FOR UPDATE re-reads, the
    ledger sums, and at most four writes.
    """
    void_after = timedelta(hours=get_settings().prediction_void_after_hours)
    now: datetime = session.execute(text("SELECT now()")).scalar_one()
    since = now.astimezone(EASTERN).date() - timedelta(days=RECHECK_DAYS)
    picks_scope = _picks_in_scope(since, recheck_season)
    predictions_scope = _predictions_in_scope(since, recheck_season)

    picks = session.execute(picks_scope).all()
    predictions = session.execute(predictions_scope).all()
    game_ids = {p.nba_game_id for p in (*picks, *predictions)}
    outcomes = game_outcomes(session, game_ids)
    decisions = {game: _decide(outcomes.get(game), now, void_after) for game in game_ids}
    games = _changed_games(picks, predictions, decisions)
    if not games:
        return _result((), {}, 0, 0)

    # Re-read the games' rows locked, so a concurrent pick write cannot change
    # a pick between its decision and the write; re-decide on those values.
    # A row that appears only now (a new open pick) is on a decided game.
    picks = session.execute(picks_scope.where(Pick.nba_game_id.in_(games)).with_for_update()).all()
    predictions = session.execute(
        predictions_scope.where(ModelPrediction.nba_game_id.in_(games)).with_for_update()
    ).all()

    changes = [
        (pick, status)
        for pick in picks
        if (status := _pick_status(pick, decisions[pick.nba_game_id])) != pick.status
    ]
    deltas = _reconcile_ledger(session, changes)
    if changes:
        session.execute(
            _UPDATE_PICKS,
            {"ids": [p.id for p, _ in changes], "statuses": [s for _, s in changes]},
        )

    prediction_changes = [
        (prediction, change)
        for prediction in predictions
        if (change := _prediction_change(prediction, decisions[prediction.nba_game_id])) is not None
    ]
    finals = [(p.id, home_won) for p, (status, home_won) in prediction_changes if status == "final"]
    voids = [p.id for p, (status, _) in prediction_changes if status == "void"]
    if finals:
        session.execute(
            _FINALIZE_PREDICTIONS,
            {"ids": [i for i, _ in finals], "home_won": [w for _, w in finals]},
        )
    if voids:
        session.execute(_VOID_PREDICTIONS, {"ids": voids})
    return _result(changes, deltas, len(finals), len(voids))


def _reconcile_ledger(session: Session, changes: Sequence[tuple[Row[Any], str]]) -> dict[int, int]:
    """Insert one ledger row per changed pick whose ledger sum differs from
    its target (points_if_correct when won, 0 otherwise); the deltas written,
    by pick id."""
    if not changes:
        return {}
    sums = {
        row.pick_id: int(row.total)
        for row in session.execute(_LEDGER_SUMS, {"ids": [p.id for p, _ in changes]})
    }
    deltas = {}
    for pick, status in changes:
        target = pick.points_if_correct if status == "won" else 0
        delta = target - sums.get(pick.id, 0)
        if delta:
            deltas[pick.id] = delta
    if deltas:
        session.execute(_INSERT_LEDGER, {"ids": list(deltas), "deltas": list(deltas.values())})
    return deltas


def _result(
    changes: Sequence[tuple[Row[Any], str]],
    deltas: dict[int, int],
    predictions_final: int,
    predictions_void: int,
) -> SettlementResult:
    def became(status: str) -> int:
        return sum(1 for _, new in changes if new == status)

    return SettlementResult(
        picks_won=became("won"),
        picks_lost=became("lost"),
        picks_voided=became("void"),
        # won <-> lost; a settled pick that becomes void counts as voided.
        picks_corrected=sum(1 for pick, new in changes if pick.status != "open" and new != "void"),
        ledger_entries=len(deltas),
        predictions_final=predictions_final,
        predictions_void=predictions_void,
        users=_users(changes, deltas),
    )


def publish(result: SettlementResult, bus: PostEventBus) -> int:
    """One PicksSettled per changed user per game day; the number published. A publish
    error is logged with the event name and exception type only (the
    message may carry ids or endpoints) and never raised: the settlement is
    already committed."""
    published = 0
    for user in result.users:
        detail = {
            "user_id": user.user_id,
            "season": user.season,
            "game_day": user.game_day.isoformat(),
            "won": user.won,
            "lost": user.lost,
            "voided": user.voided,
            "points": user.points,
            "voided_nba_game_ids": list(user.voided_nba_game_ids),
        }
        try:
            bus.publish(PICKS_SETTLED, detail)
        except Exception as exc:  # noqa: BLE001 -- counted and logged, never raised
            logger.error("%s was not published: %s", PICKS_SETTLED, type(exc).__name__)
            continue
        published += 1
    return published
