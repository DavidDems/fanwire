"""app.results.csv_writer: the season's four Kaggle-shaped CSVs rebuilt from
the raw store, byte-equal on every run (EVENTS-019,
.ai/tasks/EVENTS-019/task.json).

Expected rows are built here from the criteria's column lists, never by
calling the code under test. Records go into a real RawStore (test_store.py
pins its layout), so these tests also fail while app.results.store is
missing.
"""

from __future__ import annotations

import csv
import filecmp
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from app.events.nba_history import REQUIRED_COLUMNS
from app.events.schedule import schedule_file_name
from app.results.csv_writer import (
    GAMES_HEADER,
    PLAYER_STATS_HEADER,
    PLAYERS_HEADER,
    TEAM_STATS_HEADER,
    write_season,
)
from app.results.ids import ScheduleRow
from app.results.store import RawStore
from tests.results.support import (
    BOS,
    LAC,
    MIA,
    NYK,
    SEASON,
    quarters,
    raw_game,
    schedule_row,
)

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_FIXTURES = _BACKEND_DIR / "tests" / "fixtures" / "nba_data"
FIVE = (
    "Games.csv",
    "TeamStatistics.csv",
    "PlayerStatistics.csv",
    "Players.csv",
    "LeagueSchedule26_27.csv",
)
_PERIODS = ("q1Points", "q2Points", "q3Points", "q4Points", "ot1Points", "ot2Points", "otAllPoints")


def _fixture_header(name: str) -> tuple[str, ...]:
    with (_FIXTURES / name).open(newline="", encoding="utf-8") as f:
        return tuple(next(csv.reader(f)))


def _schedule_file(tmp_path: Path) -> Path:
    """A schedule file the writer copies byte for byte: CRLF endings and a
    trailing blank line, so a re-encoded copy would differ."""
    path = tmp_path / "source-schedule.csv"
    path.write_bytes(
        b"gameId,gameDateTimeEst,gameDay,homeTeamId,awayTeamId\r\n"
        b"22600001,2027-01-05 19:30:00,Tue,1610612738,1610612752\r\n\r\n"
    )
    return path


def _read(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _put(
    store: RawStore,
    row: ScheduleRow,
    bdl_id: int,
    when: str,
    home: str = "BOS",
    visitor: str = "NYK",
    scores: tuple[int, int] = (120, 115),
    **extra: Any,
) -> None:
    game = raw_game(
        game_id=bdl_id,
        when=when,
        home=home,
        visitor=visitor,
        home_score=scores[0],
        visitor_score=scores[1],
        **extra,
    )
    assert store.put(SEASON, row, game) is True


def _write(tmp_path: Path, store: RawStore, name: str = "out") -> Path:
    out_dir = tmp_path / name
    out_dir.mkdir()
    write_season(store, SEASON, _schedule_file(tmp_path), out_dir)
    return out_dir


def _games_row(row: ScheduleRow, est: str, home_score: int, away_score: int) -> dict[str, str]:
    expected = dict.fromkeys(GAMES_HEADER, "")
    winner = row.home_nba_team_id if home_score > away_score else row.away_nba_team_id
    expected.update(
        gameId=str(row.nba_game_id),
        gameDateTimeEst=est,
        hometeamCity=row.home_team_city,
        hometeamName=row.home_team_name,
        hometeamId=str(row.home_nba_team_id),
        awayteamCity=row.away_team_city,
        awayteamName=row.away_team_name,
        awayteamId=str(row.away_nba_team_id),
        homeScore=str(home_score),
        awayScore=str(away_score),
        winner=str(winner),
        gameLabel=row.game_label,
        gameSubLabel=row.game_sub_label,
        seriesGameNumber=row.series_game_number,
        arenaName=row.arena_name,
        arenaCity=row.arena_city,
        arenaState=row.arena_state,
    )
    return expected


def _team_rows(
    row: ScheduleRow, est: str, home_score: int, away_score: int
) -> list[dict[str, str]]:
    sides = (
        (row.home_team_city, row.home_team_name, row.home_nba_team_id, home_score, "1"),
        (row.away_team_city, row.away_team_name, row.away_nba_team_id, away_score, "0"),
    )
    result = []
    for index, (city, name, team_id, score, home) in enumerate(sides):
        o_city, o_name, o_id, o_score, _ = sides[1 - index]
        expected = dict.fromkeys(TEAM_STATS_HEADER, "")
        expected.update(
            gameId=str(row.nba_game_id),
            gameDateTimeEst=est,
            teamCity=city,
            teamName=name,
            teamId=str(team_id),
            opponentTeamCity=o_city,
            opponentTeamName=o_name,
            opponentTeamId=str(o_id),
            home=home,
            win="1" if score > o_score else "0",
            teamScore=str(score),
            opponentScore=str(o_score),
            gameLabel=row.game_label,
            gameSubLabel=row.game_sub_label,
            seriesGameNumber=row.series_game_number,
        )
        result.append(expected)
    return result


# ------------------------------------------------------------------ the headers


@pytest.mark.parametrize(
    ("name", "header"),
    [
        ("Games.csv", GAMES_HEADER),
        ("TeamStatistics.csv", TEAM_STATS_HEADER),
        ("PlayerStatistics.csv", PLAYER_STATS_HEADER),
        ("Players.csv", PLAYERS_HEADER),
    ],
)
def test_header_equals_the_fixture_and_carries_the_required_columns(
    name: str, header: tuple[str, ...]
) -> None:
    assert isinstance(header, tuple)
    assert header == _fixture_header(name)
    for column in REQUIRED_COLUMNS[name]:
        assert column in header


def test_every_loader_file_has_a_header() -> None:
    assert set(REQUIRED_COLUMNS) == {
        "Games.csv",
        "TeamStatistics.csv",
        "PlayerStatistics.csv",
        "Players.csv",
    }


# ------------------------------------------------------------------ the files


def test_write_season_writes_the_five_files(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "store")
    _put(store, schedule_row(22600001), 1001, "2027-01-06T00:30:00.000Z")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    schedule = _schedule_file(tmp_path)

    written = write_season(store, SEASON, schedule, out_dir)

    assert schedule_file_name(SEASON) == "LeagueSchedule26_27.csv"
    assert sorted(Path(p).name for p in written) == sorted(FIVE)
    assert all(Path(p).parent == out_dir for p in written)
    assert sorted(p.name for p in out_dir.iterdir()) == sorted(FIVE)
    assert (out_dir / "LeagueSchedule26_27.csv").read_bytes() == schedule.read_bytes()


def test_each_file_goes_through_a_temporary_file_and_os_replace(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = RawStore(tmp_path / "store")
    _put(store, schedule_row(22600001), 1001, "2027-01-06T00:30:00.000Z")
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    calls: list[tuple[Path, Path]] = []
    real = os.replace

    def _spy(src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        calls.append((Path(src), Path(dst)))
        real(src, dst, *args, **kwargs)

    monkeypatch.setattr(os, "replace", _spy)
    write_season(store, SEASON, _schedule_file(tmp_path), out_dir)

    by_dst = {dst.name: src for src, dst in calls if dst.parent == out_dir}
    assert sorted(by_dst) == sorted(FIVE)
    for name, src in by_dst.items():
        assert src.parent == out_dir, name
        assert src.name != name
    assert sorted(p.name for p in out_dir.iterdir()) == sorted(FIVE)


def test_format_utf8_no_bom_lf_and_whole_numbers(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "store")
    row = schedule_row(22600001, arena_name="Centre Vidéotron")
    _put(store, row, 1001, "2027-01-06T00:30:00.000Z")
    out_dir = _write(tmp_path, store)
    for name in FIVE[:4]:
        data = (out_dir / name).read_bytes()
        assert not data.startswith(b"\xef\xbb\xbf"), name
        assert b"\r" not in data, name
        assert data.endswith(b"\n"), name
        assert b".0," not in data and not data.endswith(b".0\n"), name
    games = (out_dir / "Games.csv").read_bytes()
    assert "Centre Vidéotron".encode() in games
    assert b",120,115," in games


def test_quote_minimal(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "store")
    row = schedule_row(22600001, game_sub_label="Game 1, if necessary")
    _put(store, row, 1001, "2027-01-06T00:30:00.000Z")
    out_dir = _write(tmp_path, store)
    lines = (out_dir / "Games.csv").read_text(encoding="utf-8").split("\n")
    assert lines[0] == ",".join(GAMES_HEADER)
    assert '"Game 1, if necessary"' in lines[1]
    assert lines[1].count('"') == 2


def test_player_files_are_the_header_line_only(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "store")
    _put(store, schedule_row(22600001), 1001, "2027-01-06T00:30:00.000Z")
    out_dir = _write(tmp_path, store)
    assert (out_dir / "PlayerStatistics.csv").read_bytes() == (
        ",".join(PLAYER_STATS_HEADER) + "\n"
    ).encode()
    assert (out_dir / "Players.csv").read_bytes() == (",".join(PLAYERS_HEADER) + "\n").encode()


def test_an_empty_season_writes_header_only_files(tmp_path: Path) -> None:
    out_dir = _write(tmp_path, RawStore(tmp_path / "store"))
    assert (out_dir / "Games.csv").read_bytes() == (",".join(GAMES_HEADER) + "\n").encode()
    assert (out_dir / "TeamStatistics.csv").read_bytes() == (
        ",".join(TEAM_STATS_HEADER) + "\n"
    ).encode()


# ------------------------------------------------------------------ the rows


def test_games_and_team_rows_filled_and_blank(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "store")
    row = schedule_row(
        42600102,
        tip_off=datetime(2027, 4, 22, 19, 30),
        home=LAC,
        away=MIA,
        home_team_city="LA",
        home_team_name="Clippers",
        away_team_city="Miami",
        away_team_name="Heat",
        arena_name="Intuit Dome",
        arena_city="Inglewood",
        arena_state="CA",
        game_label="East First Round",
        game_sub_label="Game 2",
        series_game_number="5.0",
    )
    _put(store, row, 1001, "2027-04-22T23:30:00.000Z", "LAC", "MIA", (99, 104), postseason=True)
    out_dir = _write(tmp_path, store)

    est = "2027-04-22 19:30:00"
    assert _read(out_dir / "Games.csv") == [_games_row(row, est, 99, 104)]
    assert _read(out_dir / "TeamStatistics.csv") == _team_rows(row, est, 99, 104)
    games = _read(out_dir / "Games.csv")[0]
    assert games["winner"] == str(MIA)
    team = _read(out_dir / "TeamStatistics.csv")
    assert [(r["teamId"], r["home"], r["win"]) for r in team] == [
        (str(LAC), "1", "0"),
        (str(MIA), "0", "1"),
    ]
    assert all(r["numMinutes"] == "" for r in team)


@pytest.mark.parametrize(
    ("when", "est"),
    [
        ("2027-01-06T00:30:00.000Z", "2027-01-05 19:30:00"),
        ("2027-01-06T03:30:00.000Z", "2027-01-05 22:30:00"),
        ("2027-04-20T23:30:00Z", "2027-04-20 19:30:00"),
        ("2027-01-05T16:30:00-08:00", "2027-01-05 19:30:00"),
        ("2027-01-05T19:30:00.500-05:00", "2027-01-05 19:30:00"),
    ],
    ids=["utc-evening", "late-tip-next-utc-day", "daylight-time", "pacific-offset", "fraction"],
)
def test_game_date_time_est_is_the_api_datetime_in_new_york(
    tmp_path: Path, when: str, est: str
) -> None:
    store = RawStore(tmp_path / "store")
    _put(store, schedule_row(22600001), 1001, when)
    out_dir = _write(tmp_path, store)
    assert _read(out_dir / "Games.csv")[0]["gameDateTimeEst"] == est
    assert [r["gameDateTimeEst"] for r in _read(out_dir / "TeamStatistics.csv")] == [est, est]


def test_rows_by_game_id_two_team_rows_per_game_home_first(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "store")
    rows = {
        22600003: schedule_row(
            22600003,
            home=NYK,
            away=BOS,
            home_team_city="New York",
            home_team_name="Knicks",
            away_team_city="Boston",
            away_team_name="Celtics",
        ),
        22600001: schedule_row(22600001),
        22600002: schedule_row(
            22600002,
            home=LAC,
            away=MIA,
            home_team_city="LA",
            home_team_name="Clippers",
            away_team_city="Miami",
            away_team_name="Heat",
        ),
    }
    # bdl ids run opposite to nba ids, so sorting by file name would fail.
    _put(store, rows[22600003], 1001, "2027-01-08T00:30:00Z", "NYK", "BOS", (100, 90))
    _put(store, rows[22600001], 1003, "2027-01-06T00:30:00Z", "BOS", "NYK", (101, 91))
    _put(store, rows[22600002], 1002, "2027-01-07T03:30:00Z", "LAC", "MIA", (102, 92))
    out_dir = _write(tmp_path, store)

    assert [r["gameId"] for r in _read(out_dir / "Games.csv")] == [
        "22600001",
        "22600002",
        "22600003",
    ]
    team = _read(out_dir / "TeamStatistics.csv")
    assert [(r["gameId"], r["teamId"], r["home"]) for r in team] == [
        ("22600001", str(BOS), "1"),
        ("22600001", str(NYK), "0"),
        ("22600002", str(LAC), "1"),
        ("22600002", str(MIA), "0"),
        ("22600003", str(NYK), "1"),
        ("22600003", str(BOS), "0"),
    ]
    assert _read(out_dir / "Games.csv")[1] == _games_row(
        rows[22600002], "2027-01-06 22:30:00", 102, 92
    )


# ------------------------------------------------------------------ line scores


def _periods(out_dir: Path) -> list[tuple[str, ...]]:
    return [tuple(r[c] for c in _PERIODS) for r in _read(out_dir / "TeamStatistics.csv")]


def _line_score_case(tmp_path: Path, scores: tuple[int, int], **extra: Any) -> Path:
    store = RawStore(tmp_path / "store")
    _put(store, schedule_row(22600001), 1001, "2027-01-06T00:30:00Z", scores=scores, **extra)
    return _write(tmp_path, store)


def test_line_score_written_when_quarters_add_up(tmp_path: Path) -> None:
    out_dir = _line_score_case(tmp_path, (120, 115), **quarters([30, 25, 28, 37], [28, 29, 29, 29]))
    assert _periods(out_dir) == [
        ("30", "25", "28", "37", "", "", ""),
        ("28", "29", "29", "29", "", "", ""),
    ]


def test_line_score_one_overtime(tmp_path: Path) -> None:
    out_dir = _line_score_case(
        tmp_path,
        (110, 108),
        **quarters([25, 25, 25, 25], [24, 26, 25, 25], home_ot=[10], visitor_ot=[8]),
    )
    assert _periods(out_dir) == [
        ("25", "25", "25", "25", "10", "", "10"),
        ("24", "26", "25", "25", "8", "", "8"),
    ]


def test_line_score_triple_overtime_sums_ot_all(tmp_path: Path) -> None:
    out_dir = _line_score_case(
        tmp_path,
        (124, 123),
        period=4,
        **quarters([25, 25, 25, 25], [26, 24, 25, 25], home_ot=[10, 8, 6], visitor_ot=[10, 8, 5]),
    )
    assert _periods(out_dir) == [
        ("25", "25", "25", "25", "10", "8", "24"),
        ("26", "24", "25", "25", "10", "8", "23"),
    ]


def test_line_score_blank_when_quarter_fields_are_absent(tmp_path: Path) -> None:
    out_dir = _line_score_case(tmp_path, (120, 115))
    assert _periods(out_dir) == [("",) * 7, ("",) * 7]


def test_line_score_blank_when_a_quarter_is_null(tmp_path: Path) -> None:
    out_dir = _line_score_case(
        tmp_path, (120, 115), **quarters([30, 25, 28, 37], [28, 29, None, 29])
    )
    assert _periods(out_dir) == [("",) * 7, ("",) * 7]


def test_line_score_blank_for_both_when_one_sum_disagrees(tmp_path: Path) -> None:
    out_dir = _line_score_case(tmp_path, (120, 115), **quarters([30, 25, 28, 36], [28, 29, 29, 29]))
    assert _periods(out_dir) == [("",) * 7, ("",) * 7]


def test_line_score_blank_when_overtime_is_missing_from_the_sum(tmp_path: Path) -> None:
    # A 4OT game: balldontlie stops at ot3, so the sum falls short.
    out_dir = _line_score_case(
        tmp_path,
        (130, 128),
        **quarters([25, 25, 25, 25], [25, 25, 25, 25], home_ot=[10, 8, 6], visitor_ot=[10, 8, 6]),
    )
    assert _periods(out_dir) == [("",) * 7, ("",) * 7]


# ------------------------------------------------------------------ byte-equal


def _fill(store: RawStore, reverse: bool) -> None:
    entries = [
        (schedule_row(22600001), 1001, "2027-01-06T00:30:00Z", "BOS", "NYK", (120, 115), {}),
        (
            schedule_row(22600002, home=LAC, away=MIA, arena_name="Centre Vidéotron"),
            1002,
            "2027-01-07T03:30:00Z",
            "LAC",
            "MIA",
            (124, 123),
            quarters([25, 25, 25, 25], [26, 24, 25, 25], home_ot=[10, 8, 6], visitor_ot=[10, 8, 5]),
        ),
        (
            schedule_row(22600003, game_sub_label="Game 1, if necessary"),
            1003,
            "2027-01-08T00:30:00Z",
            "BOS",
            "NYK",
            (99, 101),
            quarters([25, 25, 25, 24], [25, 25, 25, 26]),
        ),
    ]
    for row, bdl_id, when, home, visitor, scores, extra in (
        reversed(entries) if reverse else entries
    ):
        _put(store, row, bdl_id, when, home, visitor, scores, **extra)


def test_byte_equal_across_runs_and_store_order(tmp_path: Path) -> None:
    store = RawStore(tmp_path / "store")
    _fill(store, reverse=False)
    reversed_store = RawStore(tmp_path / "store-reversed")
    _fill(reversed_store, reverse=True)

    first = _write(tmp_path, store, "first")
    second = _write(tmp_path, store, "second")
    third = _write(tmp_path, reversed_store, "third")

    for name in FIVE:
        assert filecmp.cmp(first / name, second / name, shallow=False), name
        assert filecmp.cmp(first / name, third / name, shallow=False), name
    assert len(_read(first / "Games.csv")) == 3
