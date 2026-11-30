"""app.results.ids: a balldontlie game to its nba.com gameId through the
season's LeagueSchedule file (ET tip-off date + home + away), and a
balldontlie team to its nba.com team id through a fixed table checked
against app.events.dataset.TEAMS (EVENTS-018, .ai/tasks/EVENTS-018/task.json).

Schedule files are written into tmp_path with the real 17-column header of
LeagueSchedule25_26.csv. Every gameId here is a 2026-27 id (digits 2-3 are
"26"), so each file is read as season "2026-27".
"""

from __future__ import annotations

import ast
import csv
import socket
from datetime import UTC, date, datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.events import dataset
from app.events.dataset import DatasetError
from app.results import ids

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_FIXTURE_SCHEDULE = _BACKEND_DIR / "tests" / "fixtures" / "nba_data" / "LeagueSchedule25_26.csv"
_RESULTS_DIR = _BACKEND_DIR / "app" / "results"

SEASON = "2026-27"

# The real header of LeagueSchedule25_26.csv / LeagueSchedule26_27.csv.
HEADER = [
    "gameId",
    "gameDateTimeEst",
    "gameDay",
    "homeTeamId",
    "awayTeamId",
    "homeTeamName",
    "homeTeamCity",
    "awayTeamName",
    "awayTeamCity",
    "arenaName",
    "arenaCity",
    "arenaState",
    "gameLabel",
    "gameSubLabel",
    "gameSubtype",
    "seriesGameNumber",
    "weekNumber",
]

BOS = 1610612738
NYK = 1610612752
LAC = 1610612746
MIA = 1610612748


def _row(game_id: int, when: str, home: str = str(BOS), away: str = str(NYK), **extra: str) -> dict:
    row = {
        "gameId": str(game_id),
        "gameDateTimeEst": when,
        "gameDay": "Tue",
        "homeTeamId": home,
        "awayTeamId": away,
        "homeTeamName": "Celtics",
        "homeTeamCity": "Boston",
        "awayTeamName": "Knicks",
        "awayTeamCity": "New York",
        "arenaName": "TD Garden",
        "arenaCity": "Boston",
        "arenaState": "MA",
        "gameLabel": "",
        "gameSubLabel": "",
        "gameSubtype": "",
        "seriesGameNumber": "",
        "weekNumber": "12",
    }
    row.update(extra)
    return row


def _write(
    path: Path, rows: list[dict], header: list[str] | None = None, name: str = "sched.csv"
) -> Path:
    columns = HEADER if header is None else header
    file = path / name
    with file.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return file


def _index(tmp_path: Path, rows: list[dict], name: str = "sched.csv") -> ids.ScheduleIndex:
    return ids.read_schedule(_write(tmp_path, rows, name=name), SEASON)


def _bdl(abbreviation: str) -> tuple[int, str]:
    """The (balldontlie id, abbreviation) pair the API would send for a team."""
    team = next(t for t in ids.TEAM_TABLE if t.abbreviation == abbreviation)
    return (team.bdl_id, team.abbreviation)


# ----------------------------------------------------------------- team table


def test_team_table_is_thirty_frozen_bdl_teams() -> None:
    assert isinstance(ids.TEAM_TABLE, tuple)
    assert len(ids.TEAM_TABLE) == 30
    assert all(isinstance(team, ids.BdlTeam) for team in ids.TEAM_TABLE)
    with pytest.raises(AttributeError):
        ids.TEAM_TABLE[0].nba_team_id = 0


def test_team_table_covers_exactly_the_datasets_teams() -> None:
    assert {team.nba_team_id for team in ids.TEAM_TABLE} == set(dataset.TEAMS)


def test_team_table_abbreviations_match_the_dataset() -> None:
    for team in ids.TEAM_TABLE:
        assert team.abbreviation == dataset.TEAMS[team.nba_team_id].abbreviation


def test_team_table_bdl_ids_and_abbreviations_are_distinct() -> None:
    assert len({team.bdl_id for team in ids.TEAM_TABLE}) == 30
    assert len({team.abbreviation for team in ids.TEAM_TABLE}) == 30


def test_nba_team_id_hit() -> None:
    for team in ids.TEAM_TABLE:
        assert ids.nba_team_id(team.bdl_id, team.abbreviation) == team.nba_team_id


def test_nba_team_id_unknown_id_raises_unknown_team() -> None:
    assert 37 not in {team.bdl_id for team in ids.TEAM_TABLE}
    with pytest.raises(ids.UnknownTeam) as exc:
        ids.nba_team_id(37, "CHS")
    assert "37" in str(exc.value)
    assert "CHS" in str(exc.value)


def test_nba_team_id_mismatched_abbreviation_raises_unknown_team() -> None:
    bos_bdl_id, _ = _bdl("BOS")
    with pytest.raises(ids.UnknownTeam) as exc:
        ids.nba_team_id(bos_bdl_id, "NYK")
    assert str(bos_bdl_id) in str(exc.value)
    assert "NYK" in str(exc.value)


def test_unmatched_game_hierarchy() -> None:
    assert issubclass(ids.UnmatchedGame, Exception)
    for error in (ids.UnknownTeam, ids.NoScheduleRow, ids.AmbiguousScheduleRows):
        assert issubclass(error, ids.UnmatchedGame)


# ------------------------------------------------------------- reading the file


def test_schedule_read_columns_exact() -> None:
    assert ids.SCHEDULE_READ_COLUMNS == (
        "gameId",
        "gameDateTimeEst",
        "homeTeamId",
        "awayTeamId",
        "homeTeamCity",
        "homeTeamName",
        "awayTeamCity",
        "awayTeamName",
        "arenaName",
        "arenaCity",
        "arenaState",
        "gameLabel",
        "gameSubLabel",
        "seriesGameNumber",
    )


def test_schedule_read_columns_are_in_the_fixture_header() -> None:
    with _FIXTURE_SCHEDULE.open(newline="", encoding="utf-8") as f:
        header = next(csv.reader(f))
    assert header == HEADER
    for column in ids.SCHEDULE_READ_COLUMNS:
        assert column in header


def test_read_schedule_missing_column_raises_dataset_error(tmp_path: Path) -> None:
    header = [c for c in HEADER if c != "arenaState"]
    path = _write(tmp_path, [_row(22600001, "2027-01-05 19:30:00")], header=header)
    with pytest.raises(DatasetError):
        ids.read_schedule(path, SEASON)


def test_read_schedule_wrong_season_row_raises_dataset_error(tmp_path: Path) -> None:
    path = _write(
        tmp_path,
        [_row(22600001, "2027-01-05 19:30:00"), _row(22500002, "2027-01-06 19:30:00")],
    )
    with pytest.raises(DatasetError):
        ids.read_schedule(path, SEASON)


def test_preseason_and_all_star_rows_are_dropped(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [
            _row(12600001, "2026-10-05 19:00:00"),
            _row(32600001, "2027-02-14 20:00:00"),
        ],
    )
    assert index.on_date(date(2026, 10, 5)) == []
    assert index.on_date(date(2027, 2, 14)) == []
    with pytest.raises(ids.NoScheduleRow):
        index.match(date(2026, 10, 5), BOS, NYK)
    with pytest.raises(ids.NoScheduleRow):
        index.match(date(2027, 2, 14), BOS, NYK)


def test_stored_game_types_are_kept(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [
            _row(22600001, "2027-01-05 19:30:00"),
            _row(42600101, "2027-04-20 19:30:00"),
            _row(52600101, "2027-04-14 19:30:00"),
            _row(62600001, "2026-12-15 20:30:00"),
        ],
    )
    for game_id, day in (
        (22600001, date(2027, 1, 5)),
        (42600101, date(2027, 4, 20)),
        (52600101, date(2027, 4, 14)),
        (62600001, date(2026, 12, 15)),
    ):
        assert index.match(day, BOS, NYK).nba_game_id == game_id


def test_schedule_row_fields(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [
            _row(
                42600102,
                "2027-04-22 22:30:00",
                home=str(LAC),
                away=str(MIA),
                homeTeamName="Clippers",
                homeTeamCity="LA",
                awayTeamName="Heat",
                awayTeamCity="Miami",
                arenaName="Intuit Dome",
                arenaCity="Inglewood",
                arenaState="CA",
                gameLabel="East First Round",
                gameSubLabel="Game 2",
                seriesGameNumber="5.0",
            )
        ],
    )
    row = index.match(date(2027, 4, 22), LAC, MIA)
    assert row == ids.ScheduleRow(
        nba_game_id=42600102,
        tip_off=datetime(2027, 4, 22, 22, 30),
        time_tbd=False,
        home_nba_team_id=LAC,
        away_nba_team_id=MIA,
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
    assert row.tip_off.tzinfo is None
    assert isinstance(row.series_game_number, str)
    with pytest.raises(AttributeError):
        row.nba_game_id = 0


def test_schedule_row_blank_copy_fields_are_empty_strings(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [
            _row(
                22600001,
                "2027-01-05 19:30:00",
                arenaState="",
                gameLabel="",
                gameSubLabel="",
                seriesGameNumber="",
            )
        ],
    )
    row = index.match(date(2027, 1, 5), BOS, NYK)
    assert row.arena_state == ""
    assert row.game_label == ""
    assert row.game_sub_label == ""
    assert row.series_game_number == ""
    assert row.series_game_number is not None


def test_series_game_number_text_is_kept_as_written(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [_row(42600103, "2027-04-24 20:00:00", seriesGameNumber="Game 3")],
    )
    assert index.match(date(2027, 4, 24), BOS, NYK).series_game_number == "Game 3"


def test_time_tbd_for_midnight_start(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [
            _row(22600001, "2027-01-05 00:00:00"),
            _row(22600002, "2027-01-06 19:30:00"),
        ],
    )
    tbd = index.match(date(2027, 1, 5), BOS, NYK)
    assert tbd.time_tbd is True
    assert tbd.tip_off == datetime(2027, 1, 5, 0, 0)
    assert index.match(date(2027, 1, 6), BOS, NYK).time_tbd is False


def test_undecided_team_is_none_and_never_matches(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [
            _row(42600301, "2027-05-20 20:00:00", home="0", away=str(NYK)),
            _row(42600302, "2027-05-22 20:00:00", home=str(BOS), away=""),
        ],
    )
    first, second = (
        index.on_date(date(2027, 5, 20)),
        index.on_date(date(2027, 5, 22)),
    )
    assert [r.nba_game_id for r in first] == [42600301]
    assert first[0].home_nba_team_id is None
    assert first[0].away_nba_team_id == NYK
    assert [r.nba_game_id for r in second] == [42600302]
    assert second[0].home_nba_team_id == BOS
    assert second[0].away_nba_team_id is None
    with pytest.raises(ids.NoScheduleRow):
        index.match(date(2027, 5, 20), BOS, NYK)
    with pytest.raises(ids.NoScheduleRow):
        index.match(date(2027, 5, 22), BOS, NYK)


# ------------------------------------------------------------------- the date


def test_tip_off_date_utc_next_day_is_the_et_date() -> None:
    assert ids.tip_off_date(datetime(2027, 1, 6, 3, 30, tzinfo=UTC)) == date(2027, 1, 5)


def test_tip_off_date_in_daylight_time() -> None:
    assert ids.tip_off_date(datetime(2027, 7, 1, 23, 0, tzinfo=UTC)) == date(2027, 7, 1)


def test_tip_off_date_any_offset() -> None:
    pacific = timezone(timedelta(hours=-8))
    assert ids.tip_off_date(datetime(2027, 1, 5, 21, 30, tzinfo=pacific)) == date(2027, 1, 6)


def test_tip_off_date_naive_raises_value_error() -> None:
    with pytest.raises(ValueError):
        ids.tip_off_date(datetime(2027, 1, 5, 22, 30))


# ------------------------------------------------------------------ matching


def test_match_returns_the_one_row(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [
            _row(22600001, "2027-01-05 19:30:00"),
            _row(22600002, "2027-01-05 19:30:00", home=str(LAC), away=str(MIA)),
            _row(22600003, "2027-01-06 19:30:00"),
        ],
    )
    assert index.match(date(2027, 1, 5), BOS, NYK).nba_game_id == 22600001
    assert index.match(date(2027, 1, 5), LAC, MIA).nba_game_id == 22600002


def test_match_no_row_raises_no_schedule_row_naming_date_and_teams(tmp_path: Path) -> None:
    index = _index(tmp_path, [_row(22600001, "2027-01-05 19:30:00")])
    with pytest.raises(ids.NoScheduleRow) as exc:
        index.match(date(2027, 1, 7), BOS, NYK)
    message = str(exc.value)
    assert "2027-01-07" in message
    assert str(BOS) in message
    assert str(NYK) in message


def test_match_teams_swapped_raises_no_schedule_row(tmp_path: Path) -> None:
    index = _index(tmp_path, [_row(22600001, "2027-01-05 19:30:00")])
    with pytest.raises(ids.NoScheduleRow):
        index.match(date(2027, 1, 5), NYK, BOS)


def test_match_two_rows_raises_ambiguous_with_ascending_ids(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [
            _row(22600020, "2027-01-05 19:30:00"),
            _row(22600010, "2027-01-05 21:00:00"),
        ],
    )
    with pytest.raises(ids.AmbiguousScheduleRows) as exc:
        index.match(date(2027, 1, 5), BOS, NYK)
    message = str(exc.value)
    assert "2027-01-05" in message
    assert str(BOS) in message
    assert str(NYK) in message
    assert "22600010" in message
    assert "22600020" in message
    assert message.index("22600010") < message.index("22600020")


def test_on_date_orders_by_tip_off_then_id(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [
            _row(22600001, "2027-01-05 22:30:00"),
            _row(22600030, "2027-01-05 19:00:00", home=str(LAC), away=str(MIA)),
            _row(22600025, "2027-01-05 19:00:00", home=str(MIA), away=str(LAC)),
            _row(22600040, "2027-01-05 00:00:00", home="0", away="0"),
            _row(22600050, "2027-01-06 19:00:00"),
        ],
    )
    rows = index.on_date(date(2027, 1, 5))
    assert [r.nba_game_id for r in rows] == [22600040, 22600025, 22600030, 22600001]
    assert all(isinstance(r, ids.ScheduleRow) for r in rows)
    assert index.on_date(date(2027, 1, 4)) == []


# ----------------------------------------------------------------- match_game


def test_match_game_end_to_end(tmp_path: Path) -> None:
    index = _index(tmp_path, [_row(22600001, "2027-01-05 19:30:00")])
    row = ids.match_game(
        index, datetime(2027, 1, 6, 0, 30, tzinfo=UTC), home=_bdl("BOS"), away=_bdl("NYK")
    )
    assert row.nba_game_id == 22600001


def test_match_game_utc_next_day_matches_the_et_date(tmp_path: Path) -> None:
    index = _index(
        tmp_path,
        [
            _row(22600001, "2027-01-05 22:30:00"),
            _row(22600002, "2027-01-06 19:30:00", home=str(NYK), away=str(BOS)),
        ],
    )
    row = ids.match_game(
        index, datetime(2027, 1, 6, 3, 30, tzinfo=UTC), home=_bdl("BOS"), away=_bdl("NYK")
    )
    assert row.nba_game_id == 22600001
    assert row.tip_off == datetime(2027, 1, 5, 22, 30)


def test_match_game_unknown_team_raises_unknown_team(tmp_path: Path) -> None:
    index = _index(tmp_path, [_row(22600001, "2027-01-05 19:30:00")])
    with pytest.raises(ids.UnknownTeam):
        ids.match_game(
            index, datetime(2027, 1, 6, 0, 30, tzinfo=UTC), home=(37, "CHS"), away=_bdl("NYK")
        )


def test_match_game_teams_swapped_raises_no_schedule_row(tmp_path: Path) -> None:
    index = _index(tmp_path, [_row(22600001, "2027-01-05 19:30:00")])
    with pytest.raises(ids.NoScheduleRow):
        ids.match_game(
            index, datetime(2027, 1, 6, 0, 30, tzinfo=UTC), home=_bdl("NYK"), away=_bdl("BOS")
        )


def test_postponed_game_matches_only_in_the_new_file(tmp_path: Path) -> None:
    old = _index(tmp_path, [_row(22600500, "2027-01-10 19:30:00")], name="old.csv")
    new = _index(tmp_path, [_row(22600500, "2027-02-20 19:30:00")], name="new.csv")
    played = datetime(2027, 2, 21, 0, 30, tzinfo=UTC)  # 19:30 EST, 2027-02-20

    assert ids.match_game(new, played, home=_bdl("BOS"), away=_bdl("NYK")).nba_game_id == (22600500)
    with pytest.raises(ids.NoScheduleRow):
        ids.match_game(old, played, home=_bdl("BOS"), away=_bdl("NYK"))


# ------------------------------------------------------- boundaries and effects


def _imported_modules(tree: ast.AST) -> list[str]:
    """Every absolute module an `import` / `from ... import` names, with
    `from pkg import name` reported as `pkg.name`. Relative imports stay
    inside the package and are skipped."""
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            found.append(node.module)
            found.extend(f"{node.module}.{alias.name}" for alias in node.names)
    return found


def _allowed_app_import(module: str) -> bool:
    return module in {
        "app",
        "app.events",
        "app.events.dataset",
        "app.events.upload_check",
        "app.results",
    } or module.startswith(("app.events.dataset.", "app.events.upload_check.", "app.results."))


def test_results_package_imports_only_dataset_from_app() -> None:
    files = sorted(_RESULTS_DIR.glob("*.py"))
    assert files, f"no .py files in {_RESULTS_DIR}"
    assert _RESULTS_DIR / "ids.py" in files
    for file in files:
        modules = _imported_modules(ast.parse(file.read_text(encoding="utf-8"), str(file)))
        for module in modules:
            top = module.split(".")[0]
            assert top != "sqlalchemy", f"{file.name} imports {module}"
            assert not (module == "app.db" or module.startswith("app.db.")), (
                f"{file.name} imports {module}"
            )
            assert not (module == "app.events.models" or module.startswith("app.events.models.")), (
                f"{file.name} imports {module}"
            )
            if top == "app":
                assert _allowed_app_import(module), f"{file.name} imports {module}"


def test_no_network_and_no_file_written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = _write(tmp_path, [_row(22600001, "2027-01-05 22:30:00")])
    before = sorted(p.name for p in tmp_path.iterdir())

    def _no_network(*args: object, **kwargs: object) -> socket.socket:
        raise AssertionError("ids opened a socket")

    monkeypatch.setattr(socket, "socket", _no_network)
    index = ids.read_schedule(path, SEASON)
    row = ids.match_game(
        index, datetime(2027, 1, 6, 3, 30, tzinfo=UTC), home=_bdl("BOS"), away=_bdl("NYK")
    )
    assert row.nba_game_id == 22600001
    assert sorted(p.name for p in tmp_path.iterdir()) == before
