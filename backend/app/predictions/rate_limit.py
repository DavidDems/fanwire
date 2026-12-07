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


_PICK_WRITE_LOCK = text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))")

# Count after the lock statement finishes, so READ COMMITTED sees writes
# committed while waiting. A lock and count in one statement can retain the
# pre-wait snapshot. Use ix_picks_user_id_updated_at and the database's now()
# (the clock the pick write stamps updated_at with). Strict `>`: a row exactly
# an hour old no longer counts. No status filter: settlement leaves updated_at
# unchanged, so it never counts as a new write.
_RECENT_PICK_COUNT = text(
    "SELECT count(*) FROM picks WHERE user_id = :user_id AND updated_at > now() - interval '1 hour'"
)


class PickCountRateLimiter(PickRateLimiter):
    """Sliding-window limit: allowed while the user has fewer than
    `per_hour` picks rows updated in the last hour.

    Serialize the quota decision and write for this user on the request's
    transaction. Its commit or rollback releases the lock; different users
    use namespaced keys hashed to 64 bits. A collision only makes unrelated
    users wait. The caller must write and commit using this same session so
    no other request can consume capacity in between.
    """

    def __init__(self, session: Session, per_hour: int) -> None:
        self._session = session
        self._per_hour = per_hour

    def is_allowed(self, user_id: int) -> bool:
        self._session.execute(_PICK_WRITE_LOCK, {"key": f"predictions.pick-write:{user_id}"})
        count = self._session.execute(_RECENT_PICK_COUNT, {"user_id": user_id}).scalar_one()
        return bool(count < self._per_hour)
