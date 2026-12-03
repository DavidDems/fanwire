"""The leaderboards (ADR 0038, ADR 0040 items 1, 2 and 4): computed on read.

Two boards (points: the ledger's sum in the period; beat_model: won - lost
over settled picks against the model, season only), two periods (a calendar
month of game dates, or a season) and two scopes (global: active accounts
with a verified email and at least the minimum settled picks; following:
the viewer and the active users they follow, no minimum, no email rule).

Order: points descending, then accuracy descending (null last), then the
case-folded username, then the user id; never time. Ranks are shared
competition ranks on equal points (1, 2, 2, 4), assigned over the filtered
list, so a user left out never holds a rank. Paging is a keyset over that
order: the cursor is the last row's whole sort key, so a tie split across
two pages keeps its rank on both and no row repeats or is skipped.

Only won and lost picks count, so an open pick is on no board.

The points boards carry the ghost row, `model_row`: the featured model's
record in the period as if it had picked every game (`_model_row`). It is
never an entry and never moves a rank; Beat the model has none.
"""

from __future__ import annotations

import base64
import binascii
import json
import re
from bisect import bisect_left, bisect_right
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Literal

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from app.events.service import EASTERN
from app.predictions.models import LedgerEntry, ModelPrediction, ModelVersion, Pick
from app.predictions.schemas import (
    PredictionBoardEntryOut,
    PredictionBoardMeOut,
    PredictionBoardOut,
    PredictionBoardUserOut,
    PredictionModelRowOut,
)
from app.predictions.scoring import SCORING_RULE
from app.predictions.service import DECIDED, DISAGREES_WITH_MODEL, accuracy
from app.users.service import (
    PublicProfile,
    active_followed_user_ids,
    get_public_profiles,
    verified_user_ids,
)

#: Global minimums (ADR 0040 item 1): settled picks in a month or a season
#: for the points boards, disagreements with the model for beat_model.
MONTH_MINIMUM = 15
SEASON_MINIMUM = 50
BEAT_THE_MODEL_MINIMUM = 10
PAGE_SIZE = 50

Board = Literal["points", "beat_model"]
Period = Literal["month", "season"]
Scope = Literal["global", "following"]

BEAT_MODEL_IS_SEASON_ONLY = "beat_model_is_season_only"
BAD_KEY = "bad_key"
BAD_CURSOR = "bad_cursor"


class BoardRequestError(ValueError):
    """A board request refused as malformed (422); the message is the detail."""


class SignInRequired(Exception):
    """A following board asked for without a viewer (401)."""


def minimum(board: Board, period: Period, scope: Scope) -> int:
    """The settled picks a user needs to be listed: 0 on a following board."""
    if scope == "following":
        return 0
    if board == "beat_model":
        return BEAT_THE_MODEL_MINIMUM
    return MONTH_MINIMUM if period == "month" else SEASON_MINIMUM


# ------------------------------------------------------------------ the period


@dataclass(frozen=True)
class Window:
    """The picks a board counts: one season, and a month of game dates in it
    when `first` is set ([first, next_first))."""

    season: str
    first: date | None = None
    next_first: date | None = None


_KEY = re.compile(r"([0-9]{4})-([0-9]{2})")


def _season_label(start: int) -> str:
    return f"{start}-{(start + 1) % 100:02d}"


def window(period: Period, key: str) -> Window:
    """The window of a period key: YYYY-MM for a month, YYYY-YY with
    consecutive years for a season. A month belongs to the season that
    starts in its August or the August before (so the season filter keeps
    the indexes in use). BoardRequestError(BAD_KEY) otherwise."""
    match = _KEY.fullmatch(key)
    if match is None:
        raise BoardRequestError(BAD_KEY)
    year, part = int(match[1]), int(match[2])
    if period == "season":
        if _season_label(year) != key:
            raise BoardRequestError(BAD_KEY)
        return Window(season=key)
    if not 1 <= part <= 12:
        raise BoardRequestError(BAD_KEY)
    first = date(year, part, 1)
    next_first = date(year + part // 12, part % 12 + 1, 1)
    return Window(_season_label(year if part >= 8 else year - 1), first, next_first)


# ------------------------------------------------------------------ the rows


@dataclass(frozen=True)
class _Row:
    user_id: int
    points: int
    won: int
    lost: int

    @property
    def accuracy(self) -> float | None:
        """Rounded to 4 places, as the API shows it and the cursor carries it,
        so the order and the cursor compare the same value."""
        value = accuracy(self.won, self.lost)
        return None if value is None else round(value, 4)


def _rows(
    session: Session,
    board: Board,
    period: Window,
    *,
    minimum: int | None,
    user_ids: Collection[int] | None,
) -> list[_Row]:
    """Each user's won, lost and score in the window, one statement: users
    with at least `minimum` of the counted picks, or every one of `user_ids`
    that has one. The points board's score is the ledger's sum in the
    window; beat_model counts picks against the model, scored won - lost."""
    won = func.count().filter(Pick.status == "won").label("won")
    lost = func.count().filter(Pick.status == "lost").label("lost")
    counted = select(Pick.user_id, won, lost).where(
        Pick.season == period.season, Pick.status.in_(DECIDED)
    )
    if period.first is not None:
        counted = counted.where(Pick.game_date >= period.first, Pick.game_date < period.next_first)
    if board == "beat_model":
        counted = counted.where(DISAGREES_WITH_MODEL)
    if user_ids is not None:
        counted = counted.where(Pick.user_id.in_(user_ids))
    counted = counted.group_by(Pick.user_id)
    if minimum is not None:
        counted = counted.having(func.count() >= minimum)
    rec = counted.cte("rec")

    if board == "beat_model":
        query = select(rec.c.user_id, rec.c.won - rec.c.lost, rec.c.won, rec.c.lost)
    else:
        ledger = select(LedgerEntry.user_id, func.sum(LedgerEntry.delta).label("points")).where(
            LedgerEntry.season == period.season
        )
        if period.first is not None:
            ledger = ledger.where(
                LedgerEntry.game_date >= period.first, LedgerEntry.game_date < period.next_first
            )
        if user_ids is not None:
            ledger = ledger.where(LedgerEntry.user_id.in_(user_ids))
        pts = ledger.group_by(LedgerEntry.user_id).cte("pts")
        query = select(
            rec.c.user_id, func.coalesce(pts.c.points, 0), rec.c.won, rec.c.lost
        ).select_from(rec.outerjoin(pts, pts.c.user_id == rec.c.user_id))
    return [
        _Row(int(user_id), int(points), int(won_n), int(lost_n))
        for user_id, points, won_n, lost_n in session.execute(query)
    ]


# ------------------------------------------------------------- the ghost row

_EVEN = Decimal("0.5")
_ONE = Decimal(1)


def _eastern_midnight(day: date) -> datetime:
    return datetime.combine(day, time(0), EASTERN)


def _model_row(session: Session, period: Window) -> PredictionModelRowOut | None:
    """The featured model's record over its final predictions in the window,
    as a player who picked every game: home when home_win_prob >= 0.5, else
    away; won when that side won, for ScoringRule's points at that side's
    own probability. A month is the US Eastern date of tipoff_at; a season
    is the row's season. None with no featured model; a zero row when it has
    nothing in the window. One statement, grouped by (probability, outcome)."""
    counted = and_(
        ModelPrediction.model_id == ModelVersion.id,
        ModelPrediction.status == "final",
        ModelPrediction.home_won.is_not(None),
        ModelPrediction.season == period.season,
    )
    if period.first is not None and period.next_first is not None:
        counted = and_(
            counted,
            ModelPrediction.tipoff_at >= _eastern_midnight(period.first),
            ModelPrediction.tipoff_at < _eastern_midnight(period.next_first),
        )
    rows = session.execute(
        select(
            ModelVersion.key,
            ModelVersion.name,
            ModelPrediction.home_win_prob,
            ModelPrediction.home_won,
            func.count(ModelPrediction.id),
        )
        .select_from(ModelVersion)
        .outerjoin(ModelPrediction, counted)
        .where(ModelVersion.featured)
        .group_by(
            ModelVersion.key,
            ModelVersion.name,
            ModelPrediction.home_win_prob,
            ModelPrediction.home_won,
        )
    ).all()
    if not rows:
        return None
    points = won = lost = 0
    for _key, _name, home_win_prob, home_won, games in rows:
        if home_win_prob is None:
            continue
        picks_home = home_win_prob >= _EVEN
        if picks_home == home_won:
            side_p = home_win_prob if picks_home else _ONE - home_win_prob
            points += SCORING_RULE.points_if_correct(side_p) * games
            won += games
        else:
            lost += games
    return PredictionModelRowOut(
        model_key=rows[0].key,
        name=rows[0].name,
        points=points,
        won=won,
        lost=lost,
        accuracy=accuracy(won, lost),
    )


# -------------------------------------------------------- order and cursor

#: (-points, -accuracy with null last): the part of the sort key the rows
#: carry before their usernames are read.
_Coarse = tuple[int, float]
#: The whole sort key: the coarse part, the case-folded username, the id.
_SortKey = tuple[int, float, str, int]


def _coarse(points: int, accuracy4: float | None) -> _Coarse:
    return (-points, -(accuracy4 if accuracy4 is not None else -1.0))


def encode_cursor(row: _Row, username: str) -> str:
    """URL-safe base64, unpadded, of the compact JSON
    [points, accuracy4 or null, casefolded username, user_id]."""
    raw = json.dumps(
        [row.points, row.accuracy, username.casefold(), row.user_id], separators=(",", ":")
    )
    return base64.urlsafe_b64encode(raw.encode()).rstrip(b"=").decode()


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def decode_cursor(cursor: str) -> _SortKey:
    """The sort key a cursor carries; BoardRequestError(BAD_CURSOR) when it
    does not decode to [int, number or null, str, int]."""
    try:
        raw = base64.b64decode(cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True)
        value = json.loads(raw)
    except (binascii.Error, ValueError) as exc:
        raise BoardRequestError(BAD_CURSOR) from exc
    if not isinstance(value, list) or len(value) != 4:
        raise BoardRequestError(BAD_CURSOR)
    points, accuracy4, username, user_id = value
    number = accuracy4 is None or (
        isinstance(accuracy4, int | float) and not isinstance(accuracy4, bool)
    )
    if not (_is_int(points) and number and isinstance(username, str) and _is_int(user_id)):
        raise BoardRequestError(BAD_CURSOR)
    return (*_coarse(points, accuracy4), username, user_id)


def _ranks(ordered: list[_Row]) -> dict[int, int]:
    """Competition ranks: 1 + the number of rows with more points."""
    ranks: dict[int, int] = {}
    rank = 0
    for index, row in enumerate(ordered):
        if index == 0 or row.points != ordered[index - 1].points:
            rank = index + 1
        ranks[row.user_id] = rank
    return ranks


def _page_candidates(ordered: list[_Row], cursor: _SortKey | None) -> list[_Row]:
    """The rows of the whole (points, accuracy) groups that can hold the
    page after `cursor`: its own group, then groups until PAGE_SIZE + 1 rows
    lie past it (one more tells whether another page follows). Only these
    need their usernames read."""
    keys = [_coarse(row.points, row.accuracy) for row in ordered]
    start = end = 0
    if cursor is not None:
        start = bisect_left(keys, cursor[:2])
        end = bisect_right(keys, cursor[:2])
    end = min(len(ordered), end + PAGE_SIZE + 1)
    while 0 < end < len(ordered) and keys[end] == keys[end - 1]:
        end += 1
    return ordered[start:end]


def _user_out(profile: PublicProfile) -> PredictionBoardUserOut:
    return PredictionBoardUserOut(
        id=profile.id,
        username=profile.username,
        profile_picture_key=profile.profile_picture_key,
        avatar_inner_color=profile.avatar_inner_color,
        avatar_outer_color=profile.avatar_outer_color,
    )


# ------------------------------------------------------------------- a board


def leaderboard(
    session: Session,
    *,
    board: Board,
    period: Period,
    key: str,
    scope: Scope,
    before_rank: str | None,
    viewer_id: int | None,
) -> PredictionBoardOut:
    """One page of a board, and the viewer's own row.

    Raises BoardRequestError (beat_model for a month, a malformed key or
    cursor) before any statement, then SignInRequired for following
    without a viewer. A fixed number of statements whatever the number of
    users: the follows (following) or the email check (global), the rows,
    the viewer's row when it is not among them, the profiles, and on the
    points board the ghost row.
    """
    if board == "beat_model" and period == "month":
        raise BoardRequestError(BEAT_MODEL_IS_SEASON_ONLY)
    counted = window(period, key)
    cursor = None if before_rank is None else decode_cursor(before_rank)
    floor = minimum(board, period, scope)

    verified: set[int] = set()
    if scope == "following":
        if viewer_id is None:
            raise SignInRequired
        members = [viewer_id, *active_followed_user_ids(session, viewer_id)]
        rows = _rows(session, board, counted, minimum=None, user_ids=members)
        listed = rows
    else:
        rows = _rows(session, board, counted, minimum=floor, user_ids=None)
        candidates = {row.user_id for row in rows}
        if viewer_id is not None:
            candidates.add(viewer_id)
        verified = verified_user_ids(session, candidates)
        listed = [row for row in rows if row.user_id in verified]

    ordered = sorted(listed, key=lambda row: _coarse(row.points, row.accuracy))
    ranks = _ranks(ordered)
    candidates_page = _page_candidates(ordered, cursor)

    own: _Row | None = None
    if viewer_id is not None:
        own = next((row for row in rows if row.user_id == viewer_id), None)
        if own is None:
            found = _rows(session, board, counted, minimum=None, user_ids=[viewer_id])
            own = found[0] if found else _Row(viewer_id, 0, 0, 0)

    wanted = {row.user_id for row in candidates_page}
    if viewer_id is not None:
        wanted.add(viewer_id)
    profiles = get_public_profiles(session, wanted)

    def sort_key(row: _Row) -> _SortKey:
        name = profiles[row.user_id].username.casefold()
        return (*_coarse(row.points, row.accuracy), name, row.user_id)

    after = sorted(
        (
            row
            for row in candidates_page
            if row.user_id in profiles and (cursor is None or sort_key(row) > cursor)
        ),
        key=sort_key,
    )
    page = after[:PAGE_SIZE]
    entries = [
        PredictionBoardEntryOut(
            rank=ranks[row.user_id],
            user=_user_out(profiles[row.user_id]),
            points=row.points,
            won=row.won,
            lost=row.lost,
            accuracy=row.accuracy,
        )
        for row in page
    ]
    next_cursor = None
    if len(after) > PAGE_SIZE:
        last = page[-1]
        next_cursor = encode_cursor(last, profiles[last.user_id].username)

    me = None
    if own is not None and own.user_id in profiles:
        me = PredictionBoardMeOut(
            rank=ranks.get(own.user_id),
            user=_user_out(profiles[own.user_id]),
            points=own.points,
            won=own.won,
            lost=own.lost,
            accuracy=own.accuracy,
            picks_to_qualify=max(0, floor - (own.won + own.lost)),
            needs_verified_email=scope == "global" and own.user_id not in verified,
        )
    return PredictionBoardOut(
        entries=entries,
        me=me,
        minimum=floor,
        model_row=_model_row(session, counted) if board == "points" else None,
        next_before_rank=next_cursor,
    )
