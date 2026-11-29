"""app.results.balldontlie: the free-tier client behind ResultsSource
(EVENTS-019, .ai/tasks/EVENTS-019/task.json).

Every request goes through an injected opener (support.FakeOpener) and a
RateLimiter on a fake clock; nothing opens a socket (conftest.py) and
nothing sleeps for real. Retry waits are observed only through the fake
clock: the opener records the clock's time at each call, and the clock
moves only when the limiter's injected `sleep` is called. So every wait the
client makes, the limiter's and a 429's, must go through that one injected
sleep (how the client reaches it is the implementation's choice).

Interface pinned here beyond the criteria's words: `base_url` and
`games_path` are readable attributes of a BalldontlieSource (how a test, and
the probe, see what from_environment chose).
"""

from __future__ import annotations

import inspect
import logging
import time
import traceback
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from app.results.balldontlie import (
    BalldontlieSource,
    RateLimiter,
    SourceConfigError,
    SourceRefused,
    SourceUnavailable,
)
from app.results.source import ResultsSource
from tests.results.support import (
    SECRET,
    FakeClock,
    FakeOpener,
    FakeResponse,
    http_error,
    page,
    raw_game,
)

URL = "https://api.balldontlie.io/nba/v1/games"
# Taken at import, before conftest.py's fixture replaces urlopen for each test.
_URLOPEN = urllib.request.urlopen
DAY = date(2025, 1, 5)


def _source(
    outcomes: list[Any], key: str = "test-key", **kwargs: Any
) -> tuple[BalldontlieSource, FakeOpener, FakeClock]:
    clock = FakeClock()
    opener = FakeOpener(outcomes, clock)
    limiter = RateLimiter(clock=clock, sleep=clock.sleep)
    return BalldontlieSource(key, opener=opener, limiter=limiter, **kwargs), opener, clock


def _query(request: Any) -> dict[str, list[str]]:
    return parse_qs(urlsplit(request.full_url).query, keep_blank_values=True)


def _headers(request: Any) -> dict[str, str]:
    return {name.lower(): value for name, value in request.header_items()}


# ------------------------------------------------------------------ construction


def test_constructor_defaults() -> None:
    source = BalldontlieSource("test-key")
    assert source.base_url == "https://api.balldontlie.io"
    assert source.games_path == "/nba/v1/games"
    params = inspect.signature(BalldontlieSource).parameters
    assert params["opener"].default is _URLOPEN
    assert params["limiter"].default is None
    assert params["base_url"].kind is params["base_url"].KEYWORD_ONLY


def test_rate_limiter_defaults() -> None:
    params = inspect.signature(RateLimiter).parameters
    assert params["max_requests"].default == 4
    assert params["per_seconds"].default == 60.0
    assert params["clock"].default is time.monotonic
    assert params["sleep"].default is time.sleep


def test_source_is_a_results_source() -> None:
    def _use(results: ResultsSource) -> ResultsSource:
        return results

    source = BalldontlieSource("test-key")
    assert _use(source) is source
    assert callable(source.games)


def test_from_environment_reads_the_key_and_the_defaults(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BALLDONTLIE_API_KEY", "test-key")
    monkeypatch.delenv("BALLDONTLIE_BASE_URL", raising=False)
    monkeypatch.delenv("BALLDONTLIE_GAMES_PATH", raising=False)
    source = BalldontlieSource.from_environment()
    assert isinstance(source, BalldontlieSource)
    assert source.base_url == "https://api.balldontlie.io"
    assert source.games_path == "/nba/v1/games"


def test_from_environment_overrides(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BALLDONTLIE_API_KEY", "test-key")
    monkeypatch.setenv("BALLDONTLIE_BASE_URL", "https://example.test")
    monkeypatch.setenv("BALLDONTLIE_GAMES_PATH", "/v1/games")
    source = BalldontlieSource.from_environment()
    assert source.base_url == "https://example.test"
    assert source.games_path == "/v1/games"


def test_from_environment_unset_key_raises_naming_the_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("BALLDONTLIE_API_KEY", raising=False)
    with pytest.raises(SourceConfigError) as exc:
        BalldontlieSource.from_environment()
    assert "BALLDONTLIE_API_KEY" in str(exc.value)


@pytest.mark.parametrize("blank", ["", "   ", "\t"])
def test_from_environment_blank_key_raises_naming_the_variable(
    monkeypatch: pytest.MonkeyPatch, blank: str
) -> None:
    monkeypatch.setenv("BALLDONTLIE_API_KEY", blank)
    with pytest.raises(SourceConfigError) as exc:
        BalldontlieSource.from_environment()
    assert "BALLDONTLIE_API_KEY" in str(exc.value)


# ------------------------------------------------------------------ the request


def test_request_shape() -> None:
    games = [raw_game(game_id=1), raw_game(game_id=2)]
    source, opener, _ = _source([FakeResponse(page(games))], key="the-key")
    assert source.games([date(2025, 1, 5), date(2025, 1, 6)]) == games

    assert len(opener.requests) == 1
    request = opener.requests[0]
    assert request.get_method() == "GET"
    parts = urlsplit(request.full_url)
    assert (parts.scheme, parts.netloc, parts.path) == (
        "https",
        "api.balldontlie.io",
        "/nba/v1/games",
    )
    assert _query(request) == {"dates[]": ["2025-01-05", "2025-01-06"], "per_page": ["100"]}
    headers = _headers(request)
    assert headers["authorization"] == "the-key"
    user_agent = headers["user-agent"]
    assert user_agent
    assert "Python-urllib" not in user_agent
    assert "the-key" not in user_agent
    assert opener.timeouts == [30]


def test_request_uses_configured_base_url_and_path() -> None:
    source, opener, _ = _source(
        [FakeResponse(page([]))], base_url="https://example.test", games_path="/v1/games"
    )
    assert source.games([DAY]) == []
    parts = urlsplit(opener.requests[0].full_url)
    assert (parts.netloc, parts.path) == ("example.test", "/v1/games")


def test_two_pages_follow_the_cursor() -> None:
    first = [raw_game(game_id=1), raw_game(game_id=2)]
    second = [raw_game(game_id=3)]
    source, opener, _ = _source(
        [FakeResponse(page(first, next_cursor=77)), FakeResponse(page(second))]
    )
    assert source.games([DAY]) == first + second

    assert len(opener.requests) == 2
    assert _query(opener.requests[0]) == {"dates[]": ["2025-01-05"], "per_page": ["100"]}
    assert _query(opener.requests[1]) == {
        "dates[]": ["2025-01-05"],
        "per_page": ["100"],
        "cursor": ["77"],
    }
    for request in opener.requests:
        assert urlsplit(request.full_url).path == "/nba/v1/games"
    agents = {_headers(r)["user-agent"] for r in opener.requests}
    assert len(agents) == 1
    assert opener.timeouts == [30, 30]


def test_null_next_cursor_stops_paging() -> None:
    body = {"data": [raw_game()], "meta": {"next_cursor": None, "per_page": 100}}
    source, opener, _ = _source([FakeResponse(body)])
    assert source.games([DAY]) == [raw_game()]
    assert len(opener.requests) == 1


def test_missing_meta_stops_paging() -> None:
    source, opener, _ = _source([FakeResponse({"data": [raw_game()]})])
    assert source.games([DAY]) == [raw_game()]
    assert len(opener.requests) == 1


# ------------------------------------------------------------------ the limiter


def _window_ok(times: list[float], limit: int = 4, per: float = 60.0) -> bool:
    return all(times[i + limit] - times[i] >= per for i in range(len(times) - limit))


def test_fifth_request_waits_until_sixty_seconds_after_the_first() -> None:
    source, opener, _ = _source([FakeResponse(page([])) for _ in range(5)])
    for _ in range(5):
        source.games([DAY])
    times = opener.times
    assert len(times) == 5
    assert times[:4] == [times[0]] * 4
    assert 60.0 <= times[4] - times[0] <= 60.5


def test_no_window_holds_more_than_four_over_many_requests() -> None:
    pages = [FakeResponse(page([raw_game(game_id=n)], next_cursor=n + 1)) for n in range(10)]
    pages.append(FakeResponse(page([raw_game(game_id=10)])))
    source, opener, _ = _source(pages)
    assert [g["id"] for g in source.games([DAY])] == list(range(11))
    assert len(opener.times) == 11
    assert _window_ok(opener.times)


def test_retries_pass_through_the_limiter() -> None:
    outcomes: list[Any] = [http_error(URL, 429, retry_after="0") for _ in range(3)]
    outcomes += [FakeResponse(page([])), FakeResponse(page([]))]
    source, opener, _ = _source(outcomes)
    source.games([DAY])
    source.games([DAY])
    times = opener.times
    assert len(times) == 5
    assert times[4] - times[0] >= 60.0
    assert _window_ok(times)


# ------------------------------------------------------------------ retries


def test_429_waits_retry_after_then_sixty_then_succeeds() -> None:
    source, opener, _ = _source(
        [
            http_error(URL, 429, retry_after="7"),
            http_error(URL, 429),
            FakeResponse(page([raw_game()])),
        ]
    )
    assert source.games([DAY]) == [raw_game()]
    times = opener.times
    assert len(times) == 3
    assert 7.0 <= times[1] - times[0] < 60.0
    assert times[2] - times[1] >= 60.0


@pytest.mark.parametrize("value", ["1.5", "Wed, 21 Oct 2026 07:28:00 GMT", "soon", ""])
def test_429_with_a_retry_after_that_is_not_a_whole_number_waits_sixty(value: str) -> None:
    source, opener, _ = _source([http_error(URL, 429, retry_after=value), FakeResponse(page([]))])
    source.games([DAY])
    assert opener.times[1] - opener.times[0] >= 60.0


def test_429_three_retries_then_source_unavailable() -> None:
    source, opener, _ = _source([http_error(URL, 429, retry_after="1") for _ in range(4)])
    with pytest.raises(SourceUnavailable):
        source.games([DAY])
    assert len(opener.requests) == 4


def test_429_closes_the_error_response() -> None:
    error = http_error(URL, 429, retry_after="0")
    source, _, _ = _source([error, FakeResponse(page([]))])
    source.games([DAY])
    assert error.fp.closed


@pytest.mark.parametrize("code", [401, 403])
def test_refused_at_once(code: int) -> None:
    error = http_error(URL, code)
    source, opener, _ = _source([error])
    with pytest.raises(SourceRefused):
        source.games([DAY])
    assert len(opener.requests) == 1
    assert error.fp.closed


@pytest.mark.parametrize("code", [400, 404, 500, 502, 503])
def test_other_http_errors_are_unavailable_at_once(code: int) -> None:
    source, opener, _ = _source([http_error(URL, code)])
    with pytest.raises(SourceUnavailable):
        source.games([DAY])
    assert len(opener.requests) == 1


@pytest.mark.parametrize(
    "error",
    [urllib.error.URLError("no route to host"), TimeoutError("timed out")],
    ids=["urlerror", "timeout"],
)
def test_network_failures_are_unavailable_at_once(error: Exception) -> None:
    source, opener, _ = _source([error])
    with pytest.raises(SourceUnavailable):
        source.games([DAY])
    assert len(opener.requests) == 1


@pytest.mark.parametrize(
    "body",
    [
        b"<html><body>502 Bad Gateway</body></html>",
        b"",
        b'{"error": "nope"}',
        b'{"data": {"id": 1}}',
        b'{"data": null}',
        b"[1, 2]",
    ],
    ids=["html", "empty", "no-data", "data-object", "data-null", "list"],
)
def test_a_body_without_a_data_list_is_unavailable(body: bytes) -> None:
    source, opener, _ = _source([FakeResponse(body)])
    with pytest.raises(SourceUnavailable):
        source.games([DAY])
    assert len(opener.requests) == 1


def test_source_errors_are_exceptions() -> None:
    for error in (SourceConfigError, SourceRefused, SourceUnavailable):
        assert issubclass(error, Exception)


# ------------------------------------------------------------------ the key


def _chain_text(exc: BaseException) -> str:
    return "".join(traceback.format_exception(exc)) + repr(exc) + str(exc.args)


def test_the_key_is_never_emitted(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    errors: list[BaseException] = []

    success, opener, _ = _source([FakeResponse(page([raw_game()]))], key=SECRET)
    assert success.games([DAY]) == [raw_game()]
    assert _headers(opener.requests[0])["authorization"] == SECRET
    assert SECRET not in repr(success)
    assert SECRET not in str(success)

    refused, _, _ = _source([http_error(URL, 401)], key=SECRET)
    with pytest.raises(SourceRefused) as refused_exc:
        refused.games([DAY])
    errors.append(refused_exc.value)

    exhausted, _, _ = _source([http_error(URL, 429, retry_after="0") for _ in range(4)], key=SECRET)
    with pytest.raises(SourceUnavailable) as exhausted_exc:
        exhausted.games([DAY])
    errors.append(exhausted_exc.value)

    quoting, _, _ = _source(
        [urllib.error.URLError(f"proxy said: bad header Authorization: {SECRET}")], key=SECRET
    )
    with pytest.raises(SourceUnavailable) as quoting_exc:
        quoting.games([DAY])
    errors.append(quoting_exc.value)

    for error in errors:
        assert SECRET not in _chain_text(error)

    quoted = quoting_exc.value
    assert "[redacted]" in str(quoted)
    assert quoted.__cause__ is None
    assert quoted.__suppress_context__ is True

    for record in caplog.records:
        assert SECRET not in record.getMessage()
        assert SECRET not in str(record.args)
        if record.exc_info and record.exc_info[1] is not None:
            assert SECRET not in _chain_text(record.exc_info[1])
    assert SECRET not in caplog.text

    captured = capsys.readouterr()
    assert SECRET not in captured.out
    assert SECRET not in captured.err

    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert SECRET.encode() not in path.read_bytes(), f"{path} holds the key"
