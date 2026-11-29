"""The raw-response store: the source of truth the season's CSVs are rebuilt
from (EVENTS-019, ADR 0047).

One file per Final game at `<root>/raw/<season>/<balldontlie game id>.json`,
holding the game's nba.com id, the schedule row it matched and the raw game
object, serialised one fixed way so equal records are equal bytes. The first
writer stands: a different record for a stored id is a RawConflict and the
stored file is left as it is, so the store (and every file rebuilt from it)
only grows. Writes go through a temporary file in the target's directory and
os.replace, so a reader never sees half a file.
"""

from __future__ import annotations

import json
import os
import tempfile
from dataclasses import asdict
from pathlib import Path
from typing import Any

from app.results.ids import ScheduleRow
from app.results.source import parse_game

_TIP_OFF_FORMAT = "%Y-%m-%d %H:%M:%S"


class RawConflict(Exception):
    """A record for a stored game id that differs from the stored one."""


def write_atomically(path: Path, data: bytes) -> None:
    """`data` at `path` through a temporary file beside it and os.replace."""
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def _record_bytes(schedule_row: ScheduleRow, game: dict[str, Any]) -> bytes:
    row = asdict(schedule_row)
    row["tip_off"] = schedule_row.tip_off.strftime(_TIP_OFF_FORMAT)
    record = {"nba_game_id": schedule_row.nba_game_id, "schedule_row": row, "game": game}
    text = json.dumps(record, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n"
    return text.encode("ascii")


class RawStore:
    def __init__(self, root: Path) -> None:
        self._root = root

    def _season_dir(self, season: str) -> Path:
        return self._root / "raw" / season

    def put(self, season: str, schedule_row: ScheduleRow, game: dict[str, Any]) -> bool:
        """Store a Final game matched to `schedule_row`: True when written,
        False when the identical record is already stored. A different
        stored record raises RawConflict and is left untouched."""
        parsed = parse_game(game)
        if not parsed.is_final:
            raise ValueError(f"balldontlie game {parsed.id} is {parsed.status_state}, not final")
        game_id = parsed.id
        data = _record_bytes(schedule_row, game)
        path = self._season_dir(season) / f"{game_id}.json"
        if path.exists():
            if path.read_bytes() == data:
                return False
            raise RawConflict(
                f"{season} balldontlie game {game_id} is already stored with another record "
                f"({path}); the first record stands"
            )
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomically(path, data)
        return True

    def records(self, season: str) -> list[dict[str, Any]]:
        """The season's stored records, sorted by nba_game_id."""
        directory = self._season_dir(season)
        if not directory.is_dir():
            return []
        records = [json.loads(path.read_bytes()) for path in directory.glob("*.json")]
        return sorted(records, key=lambda record: record["nba_game_id"])
