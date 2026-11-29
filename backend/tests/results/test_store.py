"""app.results.store: the raw-response store on disk, the source of truth
the CSVs are rebuilt from (EVENTS-019, .ai/tasks/EVENTS-019/task.json).

Interface pinned here beyond the criteria's words:
- `RawStore.put(season, schedule_row, game) -> bool`: `season` is "YYYY-YY",
  `schedule_row` the ids.ScheduleRow the game matched (its nba_game_id is the
  record's), `game` the raw balldontlie object (its `id` names the file).
- The record's `schedule_row` holds every ScheduleRow field under its own
  name: `tip_off` as "%Y-%m-%d %H:%M:%S", `time_tbd` a JSON bool, team ids
  int or null, the copy fields as their text (support.schedule_row_json).
- `records(season)` returns each stored record as the dict its file holds
  (json.loads of it), sorted by nba_game_id; [] for a season with none.
"""

from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest

from app.results.store import RawConflict, RawStore
from tests.results.support import (
    LAC,
    MIA,
    SEASON,
    quarters,
    raw_game,
    record_bytes,
    schedule_row,
    schedule_row_json,
)


class _ReplaceSpy:
    def __init__(self) -> None:
        self.calls: list[tuple[Path, Path]] = []
        self._real = os.replace

    def __call__(self, src: Any, dst: Any, *args: Any, **kwargs: Any) -> None:
        self.calls.append((Path(src), Path(dst)))
        self._real(src, dst, *args, **kwargs)


@pytest.fixture()
def replace_spy(monkeypatch: pytest.MonkeyPatch) -> _ReplaceSpy:
    spy = _ReplaceSpy()
    monkeypatch.setattr(os, "replace", spy)
    return spy


def _files(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.is_file())


def test_put_writes_one_file_at_the_layout_path(tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    row = schedule_row(22600001)
    game = raw_game(game_id=1001)
    assert store.put(SEASON, row, game) is True
    path = tmp_path / "raw" / SEASON / "1001.json"
    assert _files(tmp_path) == [path]


def test_put_serialisation_is_exact(tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    row = schedule_row(
        42600102,
        tip_off=datetime(2027, 4, 22, 22, 30),
        home=LAC,
        away=MIA,
        home_team_city="LA",
        home_team_name="Clippers",
        away_team_city="Miami",
        away_team_name="Heat",
        arena_name="Centre Vidéotron",
        arena_city="Inglewood",
        arena_state="CA",
        game_label="East First Round",
        game_sub_label="Game 2",
        series_game_number="5.0",
    )
    game = raw_game(
        game_id=1002,
        home="LAC",
        visitor="MIA",
        **quarters([30, 25, 28, 37], [28, 29, 29, 29]),
        postponed=False,
    )
    store.put(SEASON, row, game)
    data = (tmp_path / "raw" / SEASON / "1002.json").read_bytes()
    assert data == record_bytes(row, game)
    assert data.endswith(b"}\n")
    assert b"\\u00e9" in data


def test_record_holds_the_schedule_row_fields(tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    row = schedule_row(22600001, time_tbd=True, home=None, tip_off=datetime(2027, 1, 5))
    game = raw_game(game_id=1001)
    store.put(SEASON, row, game)
    record = json.loads((tmp_path / "raw" / SEASON / "1001.json").read_text(encoding="ascii"))
    assert record == {
        "nba_game_id": 22600001,
        "schedule_row": schedule_row_json(row),
        "game": game,
    }
    assert record["schedule_row"]["tip_off"] == "2027-01-05 00:00:00"
    assert record["schedule_row"]["time_tbd"] is True
    assert record["schedule_row"]["home_nba_team_id"] is None


def test_put_goes_through_a_temporary_file_and_os_replace(
    tmp_path: Path, replace_spy: _ReplaceSpy
) -> None:
    store = RawStore(tmp_path)
    store.put(SEASON, schedule_row(22600001), raw_game(game_id=1001))
    final = tmp_path / "raw" / SEASON / "1001.json"
    assert len(replace_spy.calls) == 1
    src, dst = replace_spy.calls[0]
    assert dst == final
    assert src != final
    assert src.parent == final.parent
    assert not src.exists()
    assert _files(tmp_path) == [final]


def test_put_identical_record_returns_false_and_writes_nothing(
    tmp_path: Path, replace_spy: _ReplaceSpy
) -> None:
    store = RawStore(tmp_path)
    row, game = schedule_row(22600001), raw_game(game_id=1001)
    assert store.put(SEASON, row, game) is True
    path = tmp_path / "raw" / SEASON / "1001.json"
    before = (path.read_bytes(), path.stat().st_mtime_ns)
    calls = len(replace_spy.calls)

    assert store.put(SEASON, row, dict(game)) is False
    assert len(replace_spy.calls) == calls
    assert (path.read_bytes(), path.stat().st_mtime_ns) == before
    assert _files(tmp_path) == [path]


def test_put_different_record_raises_raw_conflict_and_keeps_the_first(
    tmp_path: Path, replace_spy: _ReplaceSpy
) -> None:
    store = RawStore(tmp_path)
    row = schedule_row(22600001)
    first = raw_game(game_id=1001, home_score=120, visitor_score=115)
    store.put(SEASON, row, first)
    path = tmp_path / "raw" / SEASON / "1001.json"
    before = path.read_bytes()
    calls = len(replace_spy.calls)

    with pytest.raises(RawConflict):
        store.put(SEASON, row, raw_game(game_id=1001, home_score=121, visitor_score=115))
    with pytest.raises(RawConflict):
        store.put(SEASON, schedule_row(22600009), first)

    assert path.read_bytes() == before
    assert len(replace_spy.calls) == calls
    assert _files(tmp_path) == [path]


def test_raw_conflict_is_an_exception() -> None:
    assert issubclass(RawConflict, Exception)


def test_records_sorted_by_nba_game_id(tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    entries = [
        (schedule_row(22600003), raw_game(game_id=1001)),
        (schedule_row(22600001), raw_game(game_id=1002)),
        (schedule_row(22600002), raw_game(game_id=1003)),
    ]
    for row, game in entries:
        store.put(SEASON, row, game)
    records = store.records(SEASON)
    assert [r["nba_game_id"] for r in records] == [22600001, 22600002, 22600003]
    assert [r["game"]["id"] for r in records] == [1002, 1003, 1001]
    by_id = {row.nba_game_id: (row, game) for row, game in entries}
    for record in records:
        row, game = by_id[record["nba_game_id"]]
        assert record == {
            "nba_game_id": row.nba_game_id,
            "schedule_row": schedule_row_json(row),
            "game": game,
        }


def test_records_of_a_season_with_none_is_empty(tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    assert store.records(SEASON) == []
    store.put(SEASON, schedule_row(22600001), raw_game(game_id=1001))
    assert store.records("2025-26") == []


def test_seasons_are_kept_apart(tmp_path: Path) -> None:
    store = RawStore(tmp_path)
    store.put(SEASON, schedule_row(22600001), raw_game(game_id=1001))
    store.put("2025-26", schedule_row(22500001), raw_game(game_id=1001))
    assert _files(tmp_path) == [
        tmp_path / "raw" / "2025-26" / "1001.json",
        tmp_path / "raw" / SEASON / "1001.json",
    ]
    assert [r["nba_game_id"] for r in store.records(SEASON)] == [22600001]
    assert [r["nba_game_id"] for r in store.records("2025-26")] == [22500001]
