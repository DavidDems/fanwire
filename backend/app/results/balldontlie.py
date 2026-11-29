"""balldontlie's free tier behind ResultsSource (EVENTS-019, ADR 0047).

BalldontlieSource is the Adapter (wiki/CodeContext/Standards/gof-patterns.md)
that keeps the vendor's JSON behind ResultsSource. It sends
`GET <base_url><games_path>?dates[]=...&per_page=100[&cursor=...]` with the
key as the bare `Authorization` header, follows `meta.next_cursor` until it
is absent or null, and returns the raw game objects; parsing them is
app.results.source's job.

Every request, retries included, passes through one RateLimiter: at most 4
in any 60 seconds (the free tier allows 5). A 429 waits Retry-After seconds
(a whole number) or 60, through the limiter's sleep, and is retried at most
3 times. 401 and 403 are SourceRefused; any other failure is
SourceUnavailable at once, the next sweep being the retry.

The key is never emitted: it is in the request header only, never in a
message, a log or the source's repr; an exception whose text could quote it
is re-raised with it replaced by "[redacted]" and its cause dropped.
"""

from __future__ import annotations

import http.client
import json
import os
import time
import urllib.error
import urllib.request
from collections import deque
from collections.abc import Callable, Sequence
from datetime import date
from typing import Any
from urllib.parse import urlencode

_REDACTED = "[redacted]"
_USER_AGENT = "fanwire-results/1.0"
_TIMEOUT_SECONDS = 30
_PER_PAGE = "100"
_MAX_429_RETRIES = 3
_DEFAULT_429_WAIT = 60.0

DEFAULT_BASE_URL = "https://api.balldontlie.io"
DEFAULT_GAMES_PATH = "/nba/v1/games"
KEY_VARIABLE = "BALLDONTLIE_API_KEY"

Opener = Callable[..., Any]


class SourceConfigError(Exception):
    """The environment does not configure the source (the key is unset)."""


class SourceError(Exception):
    """A request that did not answer. `status` is the HTTP status, when
    there was one."""

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class SourceRefused(SourceError):
    """401 or 403: the key was refused or the endpoint is outside the free tier."""


class SourceUnavailable(SourceError):
    """Any other failure: the next sweep is the retry."""


class RateLimiter:
    """At most `max_requests` calls of `acquire` in any `per_seconds`; every
    wait the client makes goes through the injected `sleep`."""

    def __init__(
        self,
        max_requests: int = 4,
        per_seconds: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._max = max_requests
        self._per = per_seconds
        self._clock = clock
        self._sleep = sleep
        self._sent: deque[float] = deque()

    def acquire(self) -> None:
        """Wait until one more request keeps the window within the limit,
        then count it."""
        now = self._clock()
        while self._sent and now - self._sent[0] >= self._per:
            self._sent.popleft()
        while len(self._sent) >= self._max:
            self._sleep(self._sent[0] + self._per - now)
            now = self._clock()
            while self._sent and now - self._sent[0] >= self._per:
                self._sent.popleft()
        self._sent.append(now)

    def pause(self, seconds: float) -> None:
        self._sleep(seconds)


class BalldontlieSource:
    def __init__(
        self,
        api_key: str,
        *,
        base_url: str = DEFAULT_BASE_URL,
        games_path: str = DEFAULT_GAMES_PATH,
        opener: Opener = urllib.request.urlopen,
        limiter: RateLimiter | None = None,
    ) -> None:
        self._api_key = api_key
        self.base_url = base_url
        self.games_path = games_path
        self._opener = opener
        self._limiter = limiter if limiter is not None else RateLimiter()

    @classmethod
    def from_environment(cls) -> BalldontlieSource:
        """The key from BALLDONTLIE_API_KEY (required); BALLDONTLIE_BASE_URL
        and BALLDONTLIE_GAMES_PATH override the defaults."""
        api_key = os.environ.get(KEY_VARIABLE, "")
        if not api_key.strip():
            raise SourceConfigError(f"{KEY_VARIABLE} is not set")
        return cls(
            api_key,
            base_url=os.environ.get("BALLDONTLIE_BASE_URL") or DEFAULT_BASE_URL,
            games_path=os.environ.get("BALLDONTLIE_GAMES_PATH") or DEFAULT_GAMES_PATH,
        )

    def __repr__(self) -> str:
        return f"BalldontlieSource(base_url={self.base_url!r}, games_path={self.games_path!r})"

    def games(self, dates: Sequence[date]) -> list[dict[str, Any]]:
        if not dates:
            raise ValueError("games() needs at least one date")
        query = [("dates[]", day.isoformat()) for day in dates] + [("per_page", _PER_PAGE)]
        games: list[dict[str, Any]] = []
        cursor: int | None = None
        while True:
            paged = query if cursor is None else [*query, ("cursor", str(cursor))]
            _, body = self.get(self.games_path, paged)
            games.extend(body["data"])
            cursor = _next_cursor(body)
            if cursor is None:
                return games

    def get(self, path: str, query: Sequence[tuple[str, str]]) -> tuple[int, dict[str, Any]]:
        """One GET of `path` (retrying a 429): its HTTP status and its JSON
        body, an object holding a `data` list."""
        request = urllib.request.Request(
            f"{self.base_url}{path}?{urlencode(query)}",
            headers={"Authorization": self._api_key, "User-Agent": _USER_AGENT},
            method="GET",
        )
        retries = 0
        while True:
            self._limiter.acquire()
            try:
                with self._opener(request, timeout=_TIMEOUT_SECONDS) as response:
                    status = response.status
                    payload = response.read()
            except urllib.error.HTTPError as exc:
                status = exc.code
                retry_after = exc.headers.get("Retry-After") if exc.headers else None
                exc.close()
                if status == 429 and retries < _MAX_429_RETRIES:
                    retries += 1
                    self._limiter.pause(_retry_wait(retry_after))
                    continue
                raise _http_failure(path, status) from None
            except (OSError, http.client.HTTPException) as exc:
                message = self._redact(f"{type(exc).__name__}: {exc}")
                raise SourceUnavailable(f"GET {path} failed: {message}") from None
            return status, _body(path, status, payload)

    def _redact(self, text: str) -> str:
        return text.replace(self._api_key, _REDACTED)


def _retry_wait(retry_after: str | None) -> float:
    """Retry-After's seconds when it is a whole number, else 60."""
    text = (retry_after or "").strip()
    return float(int(text)) if text.isascii() and text.isdigit() else _DEFAULT_429_WAIT


def _http_failure(path: str, status: int) -> SourceError:
    if status == 429:
        return SourceUnavailable(
            f"GET {path} answered 429 after {_MAX_429_RETRIES} retries", status
        )
    if status in (401, 403):
        return SourceRefused(
            f"GET {path} answered {status}: the key was refused or the endpoint is outside "
            "the free tier",
            status,
        )
    return SourceUnavailable(f"GET {path} answered {status}", status)


def _body(path: str, status: int, payload: bytes) -> dict[str, Any]:
    try:
        body = json.loads(payload)
    except ValueError:
        raise SourceUnavailable(
            f"GET {path} answered {status} with a body that is not JSON", status
        ) from None
    if not isinstance(body, dict) or not isinstance(body.get("data"), list):
        raise SourceUnavailable(f"GET {path} answered {status} without a data list", status)
    return body


def _next_cursor(body: dict[str, Any]) -> int | None:
    meta = body.get("meta")
    if meta is None:
        return None
    if not isinstance(meta, dict):
        raise SourceUnavailable(f"meta is {meta!r}, not an object")
    cursor = meta.get("next_cursor")
    if cursor is None:
        return None
    if not isinstance(cursor, int) or isinstance(cursor, bool):
        raise SourceUnavailable(f"meta.next_cursor is {cursor!r}, not an integer")
    return cursor
