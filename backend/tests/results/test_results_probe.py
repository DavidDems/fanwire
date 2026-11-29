"""backend/scripts/results_probe.py: the first-call probe (EVENTS-019,
.ai/tasks/EVENTS-019/task.json).

The seam: the probe gets its client from
`BalldontlieSource.from_environment()` (looked up on the class at call
time), and the tests replace that classmethod with one returning a real
BalldontlieSource over a fake opener and a fake-clock limiter. So the
"fake source" is the real adapter with HTTP faked underneath it, and the
tests count requests at the opener. `main(argv: list[str]) -> int` returns 0
when every request answered 200, else non-zero.

Printed lines pinned here (one per line, "label: value"):
    path: <games path>
    status: <HTTP status of the games request>
    games: <number of games in `data`>
    keys: <the first game's keys, sorted, joined by ", ">
    home_q1: yes|no       (any game in `data` has the key)
    postponed: yes|no     (any game in `data` has the key)
    datetime: <the first game's raw `datetime`>
and with --teams:
    teams path: <teams path>
    teams status: <HTTP status of the teams request>
    team <id> <abbreviation>   (one line per team, in the response's order)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from app.results.balldontlie import BalldontlieSource, RateLimiter
from tests.results.support import (
    SECRET,
    FakeClock,
    FakeOpener,
    FakeResponse,
    http_error,
    quarters,
    raw_game,
)

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts import results_probe

FIRST = raw_game(game_id=1, when="2025-01-05T23:00:00.000Z")
SECOND = raw_game(
    game_id=2,
    when="2025-01-06T00:30:00.000Z",
    **quarters([30, 25, 28, 37], [28, 29, 29, 29]),
)
GAMES_BODY = {"data": [FIRST, SECOND], "meta": {"next_cursor": 5, "per_page": 100}}
TEAMS_BODY = {
    "data": [
        {"id": 1, "abbreviation": "ATL", "city": "Atlanta", "name": "Hawks"},
        {"id": 2, "abbreviation": "BOS", "city": "Boston", "name": "Celtics"},
        {"id": 37, "abbreviation": "CHS", "city": "Chicago", "name": "Stags"},
    ],
    "meta": {"per_page": 100},
}


def _install(
    monkeypatch: pytest.MonkeyPatch, outcomes: list[Any], games_path: str = "/nba/v1/games"
) -> FakeOpener:
    clock = FakeClock()
    opener = FakeOpener(outcomes, clock)
    source = BalldontlieSource(
        SECRET,
        games_path=games_path,
        opener=opener,
        limiter=RateLimiter(clock=clock, sleep=clock.sleep),
    )
    monkeypatch.setenv("BALLDONTLIE_API_KEY", SECRET)
    monkeypatch.setattr(BalldontlieSource, "from_environment", classmethod(lambda cls: source))
    return opener


def _lines(capsys: pytest.CaptureFixture[str]) -> tuple[list[str], str]:
    captured = capsys.readouterr()
    assert SECRET not in captured.out
    assert SECRET not in captured.err
    return [line.rstrip() for line in captured.out.splitlines()], captured.out + captured.err


def _query(request: Any) -> dict[str, list[str]]:
    return parse_qs(urlsplit(request.full_url).query, keep_blank_values=True)


def test_one_games_request_and_its_lines(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    opener = _install(monkeypatch, [FakeResponse(GAMES_BODY)])
    assert results_probe.main(["--date", "2025-01-05"]) == 0

    assert len(opener.requests) == 1
    request = opener.requests[0]
    assert urlsplit(request.full_url).path == "/nba/v1/games"
    assert _query(request) == {"dates[]": ["2025-01-05"], "per_page": ["100"]}

    lines, _ = _lines(capsys)
    assert "path: /nba/v1/games" in lines
    assert "status: 200" in lines
    assert "games: 2" in lines
    assert "keys: " + ", ".join(sorted(FIRST)) in lines
    assert "home_q1: yes" in lines
    assert "postponed: no" in lines
    assert "datetime: 2025-01-05T23:00:00.000Z" in lines
    assert not any(line.startswith("team") for line in lines)


def test_postponed_present_and_quarters_absent(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    body = {"data": [raw_game(game_id=1, postponed=False)], "meta": {"per_page": 100}}
    _install(monkeypatch, [FakeResponse(body)])
    assert results_probe.main(["--date", "2025-01-05"]) == 0
    lines, _ = _lines(capsys)
    assert "games: 1" in lines
    assert "home_q1: no" in lines
    assert "postponed: yes" in lines


def test_teams_makes_a_second_request_on_the_teams_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    opener = _install(monkeypatch, [FakeResponse(GAMES_BODY), FakeResponse(TEAMS_BODY)])
    assert results_probe.main(["--date", "2025-01-05", "--teams"]) == 0

    assert len(opener.requests) == 2
    paths = sorted(urlsplit(r.full_url).path for r in opener.requests)
    assert paths == ["/nba/v1/games", "/nba/v1/teams"]
    teams_request = next(r for r in opener.requests if urlsplit(r.full_url).path == "/nba/v1/teams")
    assert teams_request.get_method() == "GET"
    assert _query(teams_request) == {"per_page": ["100"]}

    lines, _ = _lines(capsys)
    assert "teams path: /nba/v1/teams" in lines
    assert "teams status: 200" in lines
    team_lines = [line for line in lines if line.startswith("team ")]
    assert team_lines == ["team 1 ATL", "team 2 BOS", "team 37 CHS"]


def test_teams_path_follows_an_overridden_games_path(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    opener = _install(
        monkeypatch,
        [FakeResponse(GAMES_BODY), FakeResponse(TEAMS_BODY)],
        games_path="/v1/games",
    )
    assert results_probe.main(["--date", "2025-01-05", "--teams"]) == 0
    assert sorted(urlsplit(r.full_url).path for r in opener.requests) == [
        "/v1/games",
        "/v1/teams",
    ]
    lines, _ = _lines(capsys)
    assert "path: /v1/games" in lines
    assert "teams path: /v1/teams" in lines


def test_out_writes_the_raw_json(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    _install(monkeypatch, [FakeResponse(GAMES_BODY)])
    out = tmp_path / "probe" / "games.json"
    out.parent.mkdir()
    assert results_probe.main(["--date", "2025-01-05", "--out", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8")) == GAMES_BODY
    assert SECRET.encode() not in out.read_bytes()
    _lines(capsys)


def test_an_http_error_prints_its_status(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    url = "https://api.balldontlie.io/nba/v1/games"
    opener = _install(monkeypatch, [http_error(url, 404)])
    assert results_probe.main(["--date", "2025-01-05"]) != 0
    assert len(opener.requests) == 1
    lines, everything = _lines(capsys)
    assert "path: /nba/v1/games" in lines
    assert "status: 404" in lines
    assert SECRET not in everything


def test_the_key_is_in_no_output(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    _install(monkeypatch, [FakeResponse(GAMES_BODY), FakeResponse(TEAMS_BODY)])
    out = tmp_path / "raw.json"
    assert results_probe.main(["--date", "2025-01-05", "--teams", "--out", str(out)]) == 0
    _, everything = _lines(capsys)
    assert SECRET not in everything
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert SECRET.encode() not in path.read_bytes(), f"{path} holds the key"
