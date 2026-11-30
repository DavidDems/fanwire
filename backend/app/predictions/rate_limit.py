"""Per-user limit on pick writes (PREDICTIONS-003, ADR 0040 item 3): PUT
/predictions/picks/{nba_game_id} answers 429 once the caller has touched too
many picks rows in the last hour.

predictions/' own narrow interface, the shape of app.media.rate_limit (the
connection rule keeps each module's limiter its own).
app.predictions.dependencies.get_pick_rate_limiter wires the real
PickCountRateLimiter from Settings; FakePickRateLimiter is a test double.

Accepted gap: this counts picks rows whose updated_at is in the last hour,
not writes. Changing one pick many times is one row, and delete-then-repick
keeps the count low. That stops the bot case the limit exists for (picking
hundreds of games an hour); churn on one game is left to WAF and the stage
throttle. A true write count needs a log table the design does not have.
"""

from __future__ import annotations

import abc

from sqlalchemy import text
from sqlalchemy.orm import Session


class PickRateLimiter(abc.ABC):
    """Narrow injected interface: may `user_id` write another pick?"""

    @abc.abstractmethod
    def is_allowed(self, user_id: int) -> bool: ...


class FakePickRateLimiter(PickRateLimiter):
    """Test double: constructed with a fixed allow/deny verdict."""

    def __init__(self, verdict: bool) -> None:
        self._verdict = verdict

    def is_allowed(self, user_id: int) -> bool:
        return self._verdict


# One statement over ix_picks_user_id_updated_at, against the database's
# now() (the clock the pick write stamps updated_at with). Strict `>`: a row
# exactly an hour old no longer counts. No status filter: only a pick write
# sets updated_at, so a settlement never counts.
_RECENT_PICK_COUNT = text(
    "SELECT count(*) FROM picks WHERE user_id = :user_id AND updated_at > now() - interval '1 hour'"
)


class PickCountRateLimiter(PickRateLimiter):
    """Sliding-window limit: allowed while the user has fewer than
    `per_hour` picks rows updated in the last hour.

    Count-then-write is not atomic: writes racing at the limit can each see
    the same count and all pass, overshooting by a few. Acceptable for an
    abuse limit, like media's -- deliberately no lock."""

    def __init__(self, session: Session, per_hour: int) -> None:
        self._session = session
        self._per_hour = per_hour

    def is_allowed(self, user_id: int) -> bool:
        count = self._session.execute(_RECENT_PICK_COUNT, {"user_id": user_id}).scalar_one()
        return bool(count < self._per_hour)
