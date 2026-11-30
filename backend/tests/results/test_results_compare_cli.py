"""backend/scripts/results_compare.py: the shadow compare's CLI (EVENTS-022,
.ai/tasks/EVENTS-022/task.json).

`main(argv=None, *, now=None, opener=None) -> int` with `--api-base URL
[--season YYYY-YY]`. It reads the raw store and `sweeps.jsonl` under
RESULTS_DATA_DIR, makes exactly one `GET <api-base>/events/seasons/<season>/
schedule` through `opener` (urllib.request.urlopen's signature: the request,
`timeout=` by keyword) with no credentials, and prints the measures on
stdout in a fixed order. Exit 0 with no failure, 1 with any, 3 when the
API cannot be read. The season defaults to current_season of `now`'s US
Eastern date.

The opener is support.FakeOpener; every response body validates against
app.events.schemas.ScheduleOut. No test opens a socket (the suite's
conftest fails any).
"""

from __future__ import annotations

import socket
import sys
import urllib.error
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from app.events.schemas import ScheduleOut
from app.results.balldontlie import KEY_VARIABLE
from tests.results.support import (
    SECRET,
    FakeOpener,
    FakeResponse,
    ShadowWorld,
    http_error,
    schedule_response,
)

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts import results_compare

SEASON = "2026-27"
API = "https://fanwire.test/api"
SAT = date(2027, 1, 16)
SUN = date(2027, 1, 17)
NOW = datetime(2027, 1, 19, 15, 0, tzinfo=UTC)
PROVEN_NO = "proven: no (needs 14 game days, 100 games, 0 failures since "

G1, G2, G3, G4, G5, G6 = 22600201, 22600202, 22600203, 22600204, 22600205, 22600206


@pytest.fixture
def world(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ShadowWorld:
    directory = tmp_path / "data"
    directory.mkdir()
    monkeypatch.setenv("RESULTS_DATA_DIR", str(directory))
    monkeypatch.delenv(KEY_VARIABLE, raising=False)
    return ShadowWorld(directory)


def _opener(body: Any) -> FakeOpener:
    if isinstance(body, dict):
        ScheduleOut.model_validate(body)
    return FakeOpener([FakeResponse(body)])


def _run(
    world: ShadowWorld, argv: list[str] | None = None, now: datetime = NOW
) -> tuple[int, FakeOpener]:
    world.sweep_log()
    opener = _opener(world.schedule())
    code = results_compare.main(argv or ["--api-base", API], now=now, opener=opener)
    return code, opener


def _lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


def _url(request: Any) -> str:
    return str(getattr(request, "full_url", request))


def _failing_world(world: ShadowWorld) -> None:
    """Saturday: G1 a mismatch (written 03:30), G2 on time, G3 late (3
    sweeps, written 04:30, the date's last sweep), G4 missing. Sunday: G5
    written and matched, G6 written and awaiting Kaggle."""
    world.store_game(G1, SAT, home="BOS", away="NYK", home_score=120, away_score=115)
    world.app_final(G1, SAT, home="BOS", away="NYK", home_score=120, away_score=114)
    for game in (G2, G3):
        world.store_game(game, SAT)
        world.app_final(game, SAT)
    world.app_final(G4, SAT)
    world.line("2027-01-17T03:00:00Z", SAT, seen=[G1, G2, G3])
    world.line("2027-01-17T03:30:00Z", SAT, written=[G1], waiting=[G2, G3])
    world.line("2027-01-17T04:00:00Z", SAT, written=[G2], waiting=[G3])
    world.line("2027-01-17T04:30:00Z", SAT, written=[G3])
    for game in (G5, G6):
        world.store_game(game, SUN)
    world.app_final(G5, SUN)
    world.app_scheduled(G6, SUN)
    world.line("2027-01-18T03:00:00Z", SUN, seen=[G5, G6])
    world.line("2027-01-18T03:30:00Z", SUN, written=[G5, G6])


# ------------------------------------------------------------------- the request


def test_one_get_of_the_schedule_route_without_credentials(
    world: ShadowWorld, capsys: pytest.CaptureFixture[str]
) -> None:
    world.clean_days(SAT, [2], G1)

    code, opener = _run(world, ["--api-base", API, "--season", SEASON])

    assert code == 0
    assert len(opener.requests) == 1
    request = opener.requests[0]
    assert _url(request) == f"{API}/events/seasons/{SEASON}/schedule"
    assert opener.timeouts == [30]
    if hasattr(request, "get_method"):
        assert request.get_method() == "GET"
        assert request.data is None
        headers = {name.lower() for name, _ in request.header_items()}
        assert not headers & {"authorization", "cookie", "x-api-key"}, headers
    capsys.readouterr()


@pytest.mark.parametrize(
    ("now", "season"),
    [
        (datetime(2027, 1, 19, 15, 0, tzinfo=UTC), "2026-27"),
        # 22:00 ET on 30 September 2026: still 2025-26, though the UTC date
        # is 1 October.
        (datetime(2026, 10, 1, 2, 0, tzinfo=UTC), "2025-26"),
        (datetime(2026, 10, 1, 4, 30, tzinfo=UTC), "2026-27"),
    ],
    ids=["mid-season", "et-30-september", "et-1-october"],
)
def test_the_season_defaults_to_the_current_season_of_todays_eastern_date(
    world: ShadowWorld, capsys: pytest.CaptureFixture[str], now: datetime, season: str
) -> None:
    world.sweep_log()
    opener = _opener(schedule_response(season, []))

    assert results_compare.main(["--api-base", API], now=now, opener=opener) == 0

    assert [_url(r) for r in opener.requests] == [f"{API}/events/seasons/{season}/schedule"]
    capsys.readouterr()


# ------------------------------------------------------------------- the printout


def test_the_lines_in_order_with_every_failure(
    world: ShadowWorld, capsys: pytest.CaptureFixture[str]
) -> None:
    _failing_world(world)

    code, opener = _run(world)

    assert code == 1
    assert len(opener.requests) == 1
    out = capsys.readouterr().out
    assert _lines(out) == [
        "games compared: 1 (awaiting Kaggle: 1)",
        "game days: 1",
        "mismatches: 1",
        "missing: 1",
        "late: 1",
        f"MISMATCH {G1} scraped NYK 115 @ BOS 120, app NYK 114 @ BOS 120",
        f"MISSING {G4} 2027-01-16",
        f"LATE {G3} 3 sweeps",
        f"{PROVEN_NO}2027-01-17T04:30:00Z)",
    ]


def test_a_clean_shadow_not_yet_proven_exits_0(
    world: ShadowWorld, capsys: pytest.CaptureFixture[str]
) -> None:
    world.clean_days(SAT, [5, 4], G1)

    code, _ = _run(world)

    assert code == 0
    lines = _lines(capsys.readouterr().out)
    assert lines[:5] == [
        "games compared: 9 (awaiting Kaggle: 0)",
        "game days: 2",
        "mismatches: 0",
        "missing: 0",
        "late: 0",
    ]
    assert len(lines) == 6
    assert lines[5].startswith(PROVEN_NO), lines[5]
    assert lines[5].endswith(")")


def test_proven_yes_exits_0(world: ShadowWorld, capsys: pytest.CaptureFixture[str]) -> None:
    world.clean_days(date(2027, 1, 2), [8] * 14, 22601000)

    code, _ = _run(world)

    assert code == 0
    assert _lines(capsys.readouterr().out) == [
        "games compared: 112 (awaiting Kaggle: 0)",
        "game days: 14",
        "mismatches: 0",
        "missing: 0",
        "late: 0",
        "proven: yes",
    ]


# ------------------------------------------------------------------- exit 3


@pytest.mark.parametrize(
    "failure",
    [
        urllib.error.URLError("connection refused"),
        http_error(f"{API}/events/seasons/{SEASON}/schedule", 503),
        http_error(f"{API}/events/seasons/{SEASON}/schedule", 404),
        TimeoutError("timed out"),
        FakeResponse(b"<html>not json</html>"),
    ],
    ids=["url-error", "503", "404", "timeout", "not-json"],
)
def test_an_unreadable_api_exits_3_without_a_traceback(
    world: ShadowWorld, capsys: pytest.CaptureFixture[str], failure: Any
) -> None:
    world.clean_days(SAT, [2], G1)
    world.sweep_log()
    opener = FakeOpener([failure])

    assert results_compare.main(["--api-base", API], now=NOW, opener=opener) == 3

    assert len(opener.requests) == 1
    out, err = capsys.readouterr()
    assert "Traceback" not in out + err
    assert "proven" not in out


# ------------------------------------------------------------------- the fakes


def test_the_fake_responses_are_schedule_out(world: ShadowWorld) -> None:
    _failing_world(world)
    world.clean_days(date(2027, 1, 20), [3], 22601000)

    validated = ScheduleOut.model_validate(world.schedule())

    assert {g.status for g in validated.games} == {"final", "scheduled"}
    assert all(g.home_team is not None for g in validated.games)


def test_no_socket_is_opened(
    world: ShadowWorld, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    opened: list[object] = []

    def refuse(*args: object, **kwargs: object) -> None:
        opened.append(args)
        raise AssertionError("results_compare opened a socket")

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
    world.clean_days(SAT, [2], G1)

    code, _ = _run(world)

    assert code == 0
    assert opened == []
    capsys.readouterr()


# ------------------------------------------------------------------- the key


def test_the_key_is_never_printed_or_written(
    world: ShadowWorld, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(KEY_VARIABLE, SECRET)
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "fake-aws-secret-not-real-022")
    _failing_world(world)

    code, opener = _run(world)

    assert code == 1
    out, err = capsys.readouterr()
    for secret in (SECRET, "fake-aws-secret-not-real-022"):
        assert secret not in out
        assert secret not in err
        request = opener.requests[0]
        assert secret not in _url(request)
        if hasattr(request, "header_items"):
            assert all(secret not in value for _, value in request.header_items())
        for path in world.data_dir.rglob("*"):
            if path.is_file():
                assert secret.encode() not in path.read_bytes(), f"{secret} is in {path}"
