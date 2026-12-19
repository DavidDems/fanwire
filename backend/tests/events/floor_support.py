"""EVENTS-027 helpers: the shared fixture's 1985-86 game, re-numbered.

`copy_fixture` copies tests/fixtures/nba_data into tmp_path; `renumber_game`
gives the fixture's one 1985-86 game (Seattle SuperSonics at the Lakers, game
id GAME_1985) another game id and date in every file, so a test can place it
in another season (the era table names both teams as they are in the
fixture from 1979-80 to 2006-07, so the nickname check still holds);
`edit_box_rows` edits its PlayerStatistics lines.
"""

from __future__ import annotations

import csv
import shutil
from collections.abc import Callable
from pathlib import Path

FIXTURE_DIR = Path(__file__).resolve().parents[1] / "fixtures" / "nba_data"

GAME_1985 = 28500123
SEATTLE = 1610612760
LAKERS = 1610612747
# The 1985-86 game's players: two SuperSonics, then two Lakers.
SEATTLE_PLAYERS = (9000601, 9000602)
LAKERS_PLAYERS = (9000603, 9000604)

_GAME_FILES = ("Games.csv", "TeamStatistics.csv", "PlayerStatistics.csv")


def read_csv(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        return list(reader.fieldnames or []), list(reader)


def write_csv(path: Path, header: list[str], rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def copy_fixture(tmp_path: Path) -> Path:
    data_dir = tmp_path / "nba"
    shutil.copytree(FIXTURE_DIR, data_dir)
    return data_dir


def edit_rows(
    path: Path, where: Callable[[dict[str, str]], bool], change: Callable[[dict[str, str]], None]
) -> int:
    header, rows = read_csv(path)
    hits = [row for row in rows if where(row)]
    for row in hits:
        change(row)
    write_csv(path, header, rows)
    return len(hits)


def renumber_game(data_dir: Path, new_game_id: int, when: str) -> None:
    """Every row of GAME_1985 gets `new_game_id` and the date `when`
    ("1982-11-05 20:00:00")."""

    def change(row: dict[str, str]) -> None:
        row["gameId"] = str(new_game_id)
        row["gameDateTimeEst"] = when
        row["gameDate"] = when

    for name in _GAME_FILES:
        hits = edit_rows(data_dir / name, lambda row: row["gameId"] == str(GAME_1985), change)
        assert hits, name


def edit_box_rows(data_dir: Path, game_id: int, person_id: int, **changes: str) -> None:
    hits = edit_rows(
        data_dir / "PlayerStatistics.csv",
        lambda row: row["gameId"] == str(game_id) and row["personId"] == str(person_id),
        lambda row: row.update(changes),
    )
    assert hits == 1, (game_id, person_id)


def rename_person(data_dir: Path, old_id: int, new_id: int) -> None:
    """A player's id in Players.csv and in every box-score line."""
    for name in ("Players.csv", "PlayerStatistics.csv"):
        hits = edit_rows(
            data_dir / name,
            lambda row: row["personId"] == str(old_id),
            lambda row: row.update({"personId": str(new_id)}),
        )
        assert hits, name


# EVENTS-029 helpers: Games.csv rows appended to a copy of the fixture.

BOSTON = (1610612738, "Boston", "Celtics")
HOUSTON = (1610612745, "Houston", "Rockets")
LAKERS_TEAM = (LAKERS, "Los Angeles", "Lakers")
SEATTLE_TEAM = (SEATTLE, "Seattle", "SuperSonics")


def game_row(
    game_id: int,
    when: str,
    home: tuple[int, str, str],
    away: tuple[int, str, str],
    scores: tuple[int | None, int | None] | None,
    *,
    game_type: str,
    label: str = "",
) -> dict[str, str]:
    """One Games.csv row; `home`/`away` are (team id, city, nickname);
    `scores` None writes blank scores."""
    home_score, away_score = scores if scores is not None else (None, None)
    return {
        "gameId": str(game_id),
        "gameDateTimeEst": when,
        "hometeamCity": home[1],
        "hometeamName": home[2],
        "hometeamId": str(home[0]),
        "awayteamCity": away[1],
        "awayteamName": away[2],
        "awayteamId": str(away[0]),
        "homeScore": "" if home_score is None else str(home_score),
        "awayScore": "" if away_score is None else str(away_score),
        "winner": "",
        "gameType": game_type,
        "gameLabel": label,
        "gameDate": when,
    }


def append_games(data_dir: Path, rows: list[dict[str, str]]) -> None:
    """Add the rows to Games.csv; columns a row leaves out are blank."""
    header, existing = read_csv(data_dir / "Games.csv")
    write_csv(
        data_dir / "Games.csv", header, existing + [{c: r.get(c, "") for c in header} for r in rows]
    )
