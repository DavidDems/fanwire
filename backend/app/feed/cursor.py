"""The home feed's opaque cursor (ADR 0056 items 7, 8, 9).

It holds no server state and no list of seen posts: the sequence's seed, the
clock its weights are read at (`minted_at`, so keys don't drift between
pages), the next global position, each lane's last (key, id) and the
followed-set hash the sequence was minted under. Nothing in it is secret; a
forged one only picks a shuffle. It is user input on a public route, so
decode() checks a fixed field set, integer bounds and that each key is a
finite number Postgres can cast, and raises ValueError on anything else.
encode() validates nothing: a cursor is only ever trusted after decode().
"""

from __future__ import annotations

import base64
import dataclasses
import json
import math
import re
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.feed.weights import SEQUENCE_CAP

_MAX_CURSOR_LENGTH = 512
_MAX_BIGINT = 9_223_372_036_854_775_807
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
#: minted_at as integer microseconds since the epoch, up to the year 3000.
_MAX_MINTED_AT_US = 32_503_680_000 * 1_000_000
#: A float8 Postgres prints (and casts back) with no sign trickery or words.
_KEY_PATTERN = re.compile(r"[-+]?(\d+(\.\d*)?|\.\d+)([eE][-+]?\d{1,3})?")
_MAX_KEY_LENGTH = 32

_Bigint = Annotated[int, Field(strict=True, gt=0, le=_MAX_BIGINT)]


def _valid_key(key: str) -> str:
    if len(key) > _MAX_KEY_LENGTH or not _KEY_PATTERN.fullmatch(key):
        raise ValueError("Lane key is not a number")
    value = abs(float(key))
    # Bounded well inside float8 so Postgres' cast neither overflows nor underflows.
    if not math.isfinite(value) or not (value == 0 or 1e-300 <= value <= 1e300):
        raise ValueError("Lane key is out of range")
    return key


class _Payload(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    seed: Annotated[int, Field(ge=0, le=_MAX_BIGINT)]
    minted_at: Annotated[int, Field(ge=0, le=_MAX_MINTED_AT_US)]
    position: Annotated[int, Field(ge=0, lt=SEQUENCE_CAP)]
    followed_after: tuple[str, _Bigint] | None
    other_after: tuple[str, _Bigint] | None
    follows_hash: Annotated[str, Field(pattern=r"^[0-9a-f]{16}$")]

    @field_validator("followed_after", "other_after")
    @classmethod
    def _key_is_a_number(cls, after: tuple[str, int] | None) -> tuple[str, int] | None:
        if after is not None:
            _valid_key(after[0])
        return after


@dataclasses.dataclass(frozen=True)
class HomeFeedCursor:
    seed: int
    minted_at: datetime
    position: int
    followed_after: tuple[str, int] | None
    other_after: tuple[str, int] | None
    follows_hash: str

    def encode(self) -> str:
        payload: dict[str, Any] = {
            **dataclasses.asdict(self),
            "minted_at": (self.minted_at - _EPOCH) // timedelta(microseconds=1),
        }
        raw = json.dumps(payload, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).decode().rstrip("=")

    @classmethod
    def decode(cls, cursor: str) -> HomeFeedCursor:
        """Raises ValueError for anything but a cursor encode() could have
        written with in-range values."""
        if not cursor or len(cursor) > _MAX_CURSOR_LENGTH:
            raise ValueError("Invalid cursor length")
        raw = base64.b64decode(cursor + "=" * (-len(cursor) % 4), altchars=b"-_", validate=True)
        payload = _Payload.model_validate_json(raw)
        return cls(
            seed=payload.seed,
            minted_at=_EPOCH + timedelta(microseconds=payload.minted_at),
            position=payload.position,
            followed_after=payload.followed_after,
            other_after=payload.other_after,
            follows_hash=payload.follows_hash,
        )
