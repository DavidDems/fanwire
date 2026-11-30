"""app.results.sweep: run_sweep and run_recheck (EVENTS-020,
.ai/tasks/EVENTS-020/task.json).

The data directory under test (RESULTS_DATA_DIR on the PC):
    schedule/<schedule_copy_name(season)>   the schedule copy
    raw/<season>/<bdl id>.json              the raw store (EVENTS-019)
    out/<season>/                           write_season's five files
    state/<season>.json                     attempts and stops per "<nba id>@<date>"
    sweeps.jsonl                            one line per in-window or recheck run

The source is a recording FakeSource; the clock is the `now` argument. The
only RunReport attribute pinned is `problems`: a sequence of one-line
strings, one per game problem.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from app.results import ids
from app.results.csv_writer import schedule_copy_name
from app.results.store import RawStore
from app.results.sweep import run_recheck, run_sweep
from tests.results.support import (
    LAC,
    LAL,
    MIA,
    FakeSource,
    raw_game,
    schedule_csv_row,
    write_schedule_csv,
)

SEASON = "2026-27"
SAT = date(2027, 1, 16)  # a weekend window: 15:00 EST (20:00Z) to 02:00 EST (07:00Z)

# Game A: Saturday 15:30 EST tip-off (20:30Z), due at 23:30Z.
A_ID = 22600010
A_BDL = 5010
A_WHEN = "2027-01-16T20:30:00.000Z"
A_ROW = schedule_csv_row(A_ID, "2027-01-16 15:30:00")

# Game B: Saturday 19:00 EST tip-off (00:00Z), LAC v MIA, due at 03:00Z.
B_ID = 22600011
B_BDL = 5011
B_WHEN = "2027-01-17T00:00:00.000Z"
B_ROW = schedule_csv_row(B_ID, "2027-01-16 19:00:00", home=LAC, away=MIA)


def _utc(text: str) -> datetime:
    return datetime.fromisoformat(text).replace(tzinfo=UTC)


def _a(status_state: str = "final", **extra: Any) -> dict[str, Any]:
    return raw_game(game_id=A_BDL, when=A_WHEN, status_state=status_state, **extra)


def _b(status_state: str = "final", **extra: Any) -> dict[str, Any]:
    return raw_game(
        game_id=B_BDL, when=B_WHEN, home="LAC", visitor="MIA", status_state=status_state, **extra
    )


def _schedule_path(data_dir: Path, season: str = SEASON) -> Path:
    return data_dir / "schedule" / schedule_copy_name(season)


def _data_dir(tmp_path: Path, rows: list[dict[str, str]], season: str = SEASON) -> Path:
    data_dir = tmp_path / "data"
    write_schedule_csv(_schedule_path(data_dir, season), rows)
    return data_dir


def _state(data_dir: Path, season: str = SEASON) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((data_dir / "state" / f"{season}.json").read_text("utf-8"))
    return loaded


def _log(data_dir: Path) -> list[dict[str, Any]]:
    path = data_dir / "sweeps.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text("utf-8").splitlines() if line.strip()]


def _files(data_dir: Path) -> set[Path]:
    return {path for path in data_dir.rglob("*") if path.is_file()}


def _stored_ids(data_dir: Path, season: str = SEASON) -> list[int]:
    return [record["nba_game_id"] for record in RawStore(data_dir).records(season)]


def _store_a(data_dir: Path, **game: Any) -> None:
    """Put game A in the raw store with the schedule copy's own row."""
    row = ids.read_schedule(_schedule_path(data_dir), SEASON).on_date(SAT)[0]
    assert row.nba_game_id == A_ID
    assert RawStore(data_dir).put(SEASON, row, _a(**game)) is True


# --------------------------------------------------------------- the window


def test_outside_the_window_returns_at_once_without_a_request_or_a_file(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    before = _files(data_dir)
    source = FakeSource([_a()])

    run_sweep(_utc("2027-01-16T19:30"), source=source, data_dir=data_dir)  # Saturday 14:30

    assert source.calls == []
    assert _files(data_dir) == before


def test_a_naive_now_raises_value_error(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    with pytest.raises(ValueError):
        run_sweep(datetime(2027, 1, 16, 23, 30), source=FakeSource([_a()]), data_dir=data_dir)


def test_inside_the_window_with_nothing_due_makes_no_request(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a()])

    report = run_sweep(_utc("2027-01-16T23:00"), source=source, data_dir=data_dir)  # A due 23:30Z

    assert source.calls == []
    assert list(report.problems) == []
    assert not (data_dir / "out").exists()
    (line,) = _log(data_dir)
    assert line["requested"] is False
    assert line["due"] == []
    assert line["games"] == []


def test_a_due_game_is_requested_from_its_due_instant(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a()])

    run_sweep(_utc("2027-01-16T23:30"), source=source, data_dir=data_dir)

    assert source.calls == [[SAT]]


def test_a_final_due_game_is_written_and_the_season_rebuilt(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a()])

    report = run_sweep(_utc("2027-01-16T23:30"), source=source, data_dir=data_dir)

    assert list(report.problems) == []
    assert _stored_ids(data_dir) == [A_ID]
    assert (data_dir / "raw" / SEASON / f"{A_BDL}.json").is_file()
    games_csv = (data_dir / "out" / SEASON / "Games.csv").read_text("utf-8")
    assert str(A_ID) in games_csv
    assert (data_dir / "out" / SEASON / schedule_copy_name(SEASON)).read_bytes() == (
        _schedule_path(data_dir).read_bytes()
    )


def test_a_written_game_is_not_requested_again(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a()])

    run_sweep(_utc("2027-01-16T23:30"), source=source, data_dir=data_dir)
    run_sweep(_utc("2027-01-17T00:00"), source=source, data_dir=data_dir)

    assert source.calls == [[SAT]]


def test_one_request_covers_every_due_game_of_the_day(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW, B_ROW])
    source = FakeSource([_a(), _b()])

    report = run_sweep(_utc("2027-01-17T03:00"), source=source, data_dir=data_dir)

    assert source.calls == [[SAT]]
    assert list(report.problems) == []
    assert _stored_ids(data_dir) == [A_ID, B_ID]
    assert sorted(_log(data_dir)[0]["due"]) == [A_ID, B_ID]


def test_only_the_window_days_games_are_asked_for(tmp_path: Path) -> None:
    """Friday's unwritten game is not Saturday's: the Saturday sweep asks
    for Saturday only, and lists only Saturday's due game."""
    friday = schedule_csv_row(22600005, "2027-01-15 19:30:00", home=LAL, away=MIA)
    data_dir = _data_dir(tmp_path, [friday, A_ROW])
    source = FakeSource([_a()])

    run_sweep(_utc("2027-01-16T23:30"), source=source, data_dir=data_dir)

    assert source.calls == [[SAT]]
    assert _log(data_dir)[0]["due"] == [A_ID]


# ---------------------------------------------------------------- retries

_EIGHT_SWEEPS = [
    _utc("2027-01-16T23:30") + timedelta(minutes=30 * n) for n in range(8)
]  # 23:30Z to 03:00Z, all inside Saturday's window
_NINTH_SWEEP = _utc("2027-01-17T03:30")
_RECHECK = _utc("2027-01-17T15:00")  # Sunday 10:00 EST


@pytest.mark.parametrize("returned", [True, False], ids=["in_progress", "not_returned"])
def test_a_game_not_final_is_tried_by_eight_sweeps_then_only_by_the_recheck(
    tmp_path: Path, returned: bool
) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a("in_progress", home_score=50, visitor_score=48)] if returned else [])

    for now in _EIGHT_SWEEPS:
        run_sweep(now, source=source, data_dir=data_dir)
    assert source.calls == [[SAT]] * 8
    assert _state(data_dir)[f"{A_ID}@2027-01-16"]["attempts"] == 8

    run_sweep(_NINTH_SWEEP, source=source, data_dir=data_dir)
    assert len(source.calls) == 8, "a ninth sweep asked for a game past its 8 attempts"
    assert _log(data_dir)[-1]["requested"] is False

    report = run_recheck(_RECHECK, source=source, data_dir=data_dir)
    assert source.calls == [[SAT]] * 9
    assert _state(data_dir)[f"{A_ID}@2027-01-16"]["attempts"] == 8, "the recheck counted an attempt"
    problems = list(report.problems)
    assert len(problems) == 1
    assert "still not Final a day later" in problems[0]
    assert str(A_ID) in problems[0]
    assert _stored_ids(data_dir) == []


def test_each_sweep_records_the_last_status_state(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a("in_progress", home_score=50, visitor_score=48)])

    run_sweep(_EIGHT_SWEEPS[0], source=source, data_dir=data_dir)

    assert _state(data_dir)[f"{A_ID}@2027-01-16"] == {
        "attempts": 1,
        "stopped": None,
        "last_status_state": "in_progress",
    }


def test_the_recheck_writes_a_game_that_turned_final(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a("in_progress", home_score=50, visitor_score=48)])
    for now in _EIGHT_SWEEPS:
        run_sweep(now, source=source, data_dir=data_dir)

    source.answer = [_a()]
    report = run_recheck(_RECHECK, source=source, data_dir=data_dir)

    assert list(report.problems) == []
    assert _stored_ids(data_dir) == [A_ID]
    assert str(A_ID) in (data_dir / "out" / SEASON / "Games.csv").read_text("utf-8")


@pytest.mark.parametrize("stop", ["postponed", "canceled"])
def test_a_postponed_or_canceled_game_is_never_requested_again(tmp_path: Path, stop: str) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a(stop, home_score=0, visitor_score=0)])

    run_sweep(_EIGHT_SWEEPS[0], source=source, data_dir=data_dir)
    assert source.calls == [[SAT]]
    assert _state(data_dir)[f"{A_ID}@2027-01-16"] == {
        "attempts": 0,
        "stopped": stop,
        "last_status_state": stop,
    }

    for now in _EIGHT_SWEEPS[1:]:
        run_sweep(now, source=source, data_dir=data_dir)
    run_recheck(_RECHECK, source=source, data_dir=data_dir)

    assert source.calls == [[SAT]]
    assert _state(data_dir)[f"{A_ID}@2027-01-16"]["attempts"] == 0
    assert _stored_ids(data_dir) == []


def test_a_postponed_game_on_a_new_date_is_pending_again(tmp_path: Path) -> None:
    """State is keyed by (game, date): the schedule moves the postponed game
    to Wednesday 2027-01-20 and that date starts clean."""
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a("postponed", home_score=0, visitor_score=0)])
    run_sweep(_EIGHT_SWEEPS[0], source=source, data_dir=data_dir)

    write_schedule_csv(_schedule_path(data_dir), [schedule_csv_row(A_ID, "2027-01-20 19:30:00")])
    moved = raw_game(
        game_id=A_BDL,
        when="2027-01-21T00:30:00.000Z",
        status_state="in_progress",
        home_score=50,
        visitor_score=48,
    )
    source.answer = [moved]
    run_sweep(_utc("2027-01-21T03:30"), source=source, data_dir=data_dir)  # Wed 22:30 EST

    assert source.calls == [[SAT], [date(2027, 1, 20)]]
    state = _state(data_dir)
    assert state[f"{A_ID}@2027-01-16"]["stopped"] == "postponed"
    assert state[f"{A_ID}@2027-01-20"] == {
        "attempts": 1,
        "stopped": None,
        "last_status_state": "in_progress",
    }


# ------------------------------------------------------------------ problems


def test_an_unmatched_final_game_is_a_problem_and_writes_nothing(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    stranger = raw_game(game_id=9001, when=A_WHEN, home="LAL", visitor="MIA")
    source = FakeSource([stranger])

    report = run_sweep(_EIGHT_SWEEPS[0], source=source, data_dir=data_dir)

    assert len(list(report.problems)) == 1
    assert _stored_ids(data_dir) == []
    assert not (data_dir / "out").exists()
    assert _state(data_dir)[f"{A_ID}@2027-01-16"]["attempts"] == 1
    (entry,) = _log(data_dir)[0]["games"]
    assert entry["bdl_game_id"] == 9001
    assert entry["nba_game_id"] is None
    assert entry["written"] is False
    assert isinstance(entry["problem"], str) and entry["problem"]


def test_layout_drift_is_a_problem_for_that_game_only(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW, B_ROW])
    drifted = _b()
    del drifted["status_state"]
    source = FakeSource([_a(), drifted])

    report = run_sweep(_utc("2027-01-17T03:00"), source=source, data_dir=data_dir)

    assert len(list(report.problems)) == 1
    assert _stored_ids(data_dir) == [A_ID]
    assert _state(data_dir)[f"{B_ID}@2027-01-16"]["attempts"] == 1


def test_a_raw_conflict_is_a_problem_and_the_stored_record_stands(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW, B_ROW])
    _store_a(data_dir)
    stored = (data_dir / "raw" / SEASON / f"{A_BDL}.json").read_bytes()
    source = FakeSource([_a(home_score=121), _b("in_progress", home_score=50, visitor_score=48)])

    report = run_sweep(_utc("2027-01-17T03:00"), source=source, data_dir=data_dir)

    assert source.calls == [[SAT]]
    assert len(list(report.problems)) == 1
    assert (data_dir / "raw" / SEASON / f"{A_BDL}.json").read_bytes() == stored


# ------------------------------------------------------------- DST nights


def test_the_spring_forward_game_is_tried_only_by_the_recheck(tmp_path: Path) -> None:
    """A 23:30 EST tip-off on 2027-03-13 is due at 07:30Z, after that
    night's last sweep (06:30Z)."""
    row = schedule_csv_row(22600900, "2027-03-13 23:30:00")
    data_dir = _data_dir(tmp_path, [row])
    source = FakeSource([raw_game(game_id=6900, when="2027-03-14T04:30:00.000Z")])

    instant = _utc("2027-03-13T12:00")
    while instant <= _utc("2027-03-14T12:00"):
        run_sweep(instant, source=source, data_dir=data_dir)
        instant += timedelta(minutes=30)
    assert source.calls == []

    run_recheck(_utc("2027-03-14T14:00"), source=source, data_dir=data_dir)  # 10:00 EDT
    assert source.calls == [[date(2027, 3, 13)]]
    assert _stored_ids(data_dir) == [22600900]


def test_the_fall_back_game_is_due_at_the_second_0130(tmp_path: Path) -> None:
    season = "2027-28"
    row = schedule_csv_row(22700010, "2027-11-06 23:30:00")
    data_dir = _data_dir(tmp_path, [row], season=season)
    source = FakeSource([raw_game(game_id=7010, when="2027-11-07T03:30:00.000Z")])

    run_sweep(_utc("2027-11-07T05:30"), source=source, data_dir=data_dir)  # 01:30 EDT
    run_sweep(_utc("2027-11-07T06:00"), source=source, data_dir=data_dir)  # 01:00 EST
    assert source.calls == []

    run_sweep(_utc("2027-11-07T06:30"), source=source, data_dir=data_dir)  # 01:30 EST
    assert source.calls == [[date(2027, 11, 6)]]
    assert _stored_ids(data_dir, season) == [22700010]
    assert (data_dir / "out" / season / "Games.csv").is_file()
    assert _log(data_dir)[-1]["season"] == season


# ------------------------------------------------------------------ recheck


def test_the_recheck_defaults_to_the_day_before_nows_et_date(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a()])

    run_recheck(_RECHECK, source=source, data_dir=data_dir)

    assert source.calls == [[SAT]]
    line = _log(data_dir)[-1]
    assert line["mode"] == "recheck"
    assert line["day"] == "2027-01-16"


def test_the_recheck_uses_the_et_date_not_the_utc_date(tmp_path: Path) -> None:
    """03:00Z on Monday 18 January is Sunday 22:00 EST: the day before is
    Saturday."""
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a()])

    run_recheck(_utc("2027-01-18T03:00"), source=source, data_dir=data_dir)

    assert source.calls == [[SAT]]


def test_the_recheck_targets_an_explicit_day(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    source = FakeSource([_a()])

    run_recheck(_utc("2027-01-25T15:00"), source=source, data_dir=data_dir, day=SAT)

    assert source.calls == [[SAT]]
    assert _stored_ids(data_dir) == [A_ID]


def test_the_recheck_makes_no_request_when_every_game_is_written(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW])
    _store_a(data_dir)
    source = FakeSource([_a()])

    report = run_recheck(_RECHECK, source=source, data_dir=data_dir)

    assert source.calls == []
    assert list(report.problems) == []
    (line,) = _log(data_dir)
    assert line["requested"] is False


# ------------------------------------------------------------ state and log


def _assert_sorted_keys(text: str) -> None:
    def hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        keys = [key for key, _ in pairs]
        assert keys == sorted(keys), f"keys not sorted: {keys}"
        return dict(pairs)

    json.loads(text, object_pairs_hook=hook)


def test_the_state_file_is_canonical_json_keyed_by_game_and_date(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW, B_ROW])
    source = FakeSource([_a("in_progress", home_score=50, visitor_score=48)])

    run_sweep(_utc("2027-01-17T03:00"), source=source, data_dir=data_dir)

    text = (data_dir / "state" / f"{SEASON}.json").read_text("utf-8")
    _assert_sorted_keys(text)
    state = json.loads(text)
    assert {f"{A_ID}@2027-01-16", f"{B_ID}@2027-01-16"} <= set(state)
    for key, entry in state.items():
        assert re.fullmatch(r"\d{8}@\d{4}-\d{2}-\d{2}", key)
        assert set(entry) == {"attempts", "stopped", "last_status_state"}
    # B was due and pending but not returned: an attempt, no status seen.
    assert state[f"{B_ID}@2027-01-16"]["attempts"] == 1
    assert state[f"{B_ID}@2027-01-16"]["stopped"] is None


def test_every_sweep_log_line_has_the_pinned_keys(tmp_path: Path) -> None:
    data_dir = _data_dir(tmp_path, [A_ROW, B_ROW])
    source = FakeSource([_a(), _b("in_progress", home_score=50, visitor_score=48)])

    run_sweep(_utc("2027-01-17T03:00"), source=source, data_dir=data_dir)
    run_sweep(_utc("2027-01-17T03:30"), source=FakeSource([]), data_dir=data_dir)
    run_sweep(_utc("2027-01-17T08:00"), source=FakeSource([]), data_dir=data_dir)  # outside
    run_recheck(_RECHECK, source=FakeSource([]), data_dir=data_dir)

    lines = _log(data_dir)
    assert [line["mode"] for line in lines] == ["sweep", "sweep", "recheck"]
    for line in lines:
        assert set(line) == {
            "at",
            "mode",
            "day",
            "season",
            "requested",
            "due",
            "games",
            "invoked",
        }
        # EVENTS-022: the sweep itself never invokes the load.
        assert line["invoked"] is False
        assert line["at"].endswith("Z")
        assert line["day"] == "2027-01-16"
        assert line["season"] == SEASON
    assert [datetime.fromisoformat(line["at"]) for line in lines] == [
        _utc("2027-01-17T03:00"),
        _utc("2027-01-17T03:30"),
        _RECHECK,
    ]

    first = lines[0]
    assert first["requested"] is True
    assert sorted(first["due"]) == [A_ID, B_ID]
    games = sorted(first["games"], key=lambda game: game["bdl_game_id"])
    assert games == [
        {
            "bdl_game_id": A_BDL,
            "nba_game_id": A_ID,
            "status_state": "final",
            "written": True,
            "problem": None,
        },
        {
            "bdl_game_id": B_BDL,
            "nba_game_id": B_ID,
            "status_state": "in_progress",
            "written": False,
            "problem": None,
        },
    ]
