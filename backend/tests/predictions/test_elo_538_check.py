"""PREDICTIONS-007 deliverable 0: backend/scripts/elo_538_check.py.

`elo_538_check.py PATH [--from-year 2004] [--to-year 2015]` reads a local
copy of 538's nbaallelo.csv and recomputes each counted row's `elo_n` and
`forecast` with `app.predictions.forecasting.elo` (never a second copy of the
formula). Run in process through `main(argv) -> int`; the CSVs are built in
tmp_path with the published header and rows generated from elo.py itself.
"""

from __future__ import annotations

import ast
import csv
import hashlib
import sys
from pathlib import Path

from app.predictions.forecasting.elo import home_rating_change, win_probability

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts import elo_538_check

SCRIPT = BACKEND_ROOT / "scripts" / "elo_538_check.py"

# The data dictionary of github.com/fivethirtyeight/data nba-elo/README.md.
HEADER = [
    "gameorder",
    "game_id",
    "lg_id",
    "_iscopy",
    "year_id",
    "date_game",
    "is_playoffs",
    "team_id",
    "fran_id",
    "pts",
    "elo_i",
    "elo_n",
    "win_equiv",
    "opp_id",
    "opp_fran",
    "opp_pts",
    "opp_elo_i",
    "opp_elo_n",
    "game_location",
    "game_result",
    "forecast",
    "notes",
]


def team_elo_n(elo_i: float, opp_elo_i: float, pts: int, opp_pts: int, location: str) -> float:
    """The row's team's rating after the game, from elo.py."""
    if location == "H":
        return elo_i + home_rating_change(elo_i, opp_elo_i, pts, opp_pts, 100)
    if location == "A":
        return elo_i - home_rating_change(opp_elo_i, elo_i, opp_pts, pts, 100)
    return elo_i + home_rating_change(elo_i, opp_elo_i, pts, opp_pts, 0)


def team_forecast(elo_i: float, opp_elo_i: float, location: str) -> float:
    if location == "H":
        return win_probability(elo_i, opp_elo_i, 100)
    if location == "A":
        return 1 - win_probability(opp_elo_i, elo_i, 100)
    return win_probability(elo_i, opp_elo_i, 0)


_OPPOSITE = {"H": "A", "A": "H", "N": "N"}


def game_rows(
    gameorder: int,
    year_id: int,
    team: str,
    opp: str,
    pts: int,
    opp_pts: int,
    elo_i: float,
    opp_elo_i: float,
    location: str,
) -> list[dict[str, object]]:
    """A game as 538 publishes it: two rows, the first with _iscopy 0."""
    rows = []
    for iscopy, (t, o, p, op, ei, oei, loc) in enumerate(
        [
            (team, opp, pts, opp_pts, elo_i, opp_elo_i, location),
            (opp, team, opp_pts, pts, opp_elo_i, elo_i, _OPPOSITE[location]),
        ]
    ):
        elo_n = team_elo_n(ei, oei, p, op, loc)
        opp_elo_n = team_elo_n(oei, ei, op, p, _OPPOSITE[loc])
        rows.append(
            {
                "gameorder": gameorder,
                "game_id": f"{year_id}0101{t}",
                "lg_id": "NBA",
                "_iscopy": iscopy,
                "year_id": year_id,
                "date_game": "1/1/2010",
                "is_playoffs": 0,
                "team_id": t,
                "fran_id": t,
                "pts": p,
                "elo_i": f"{ei:.4f}",
                "elo_n": f"{elo_n:.4f}",
                "win_equiv": "41.0",
                "opp_id": o,
                "opp_fran": o,
                "opp_pts": op,
                "opp_elo_i": f"{oei:.4f}",
                "opp_elo_n": f"{opp_elo_n:.4f}",
                "game_location": loc,
                "game_result": "W" if p > op else "L",
                "forecast": f"{team_forecast(ei, oei, loc):.6f}",
                "notes": "",
            }
        )
    return rows


def four_games(year_id: int = 2010) -> list[dict[str, object]]:
    """Four games whose _iscopy 0 rows are H, A, H and N."""
    return [
        *game_rows(1, year_id, "AAA", "BBB", 110, 100, 1500.0, 1500.0, "H"),
        *game_rows(2, year_id, "CCC", "DDD", 95, 105, 1450.0, 1600.0, "A"),
        *game_rows(3, year_id, "BBB", "CCC", 101, 99, 1480.25, 1530.5, "H"),
        *game_rows(4, year_id, "DDD", "AAA", 120, 110, 1550.0, 1500.0, "N"),
    ]


def write_csv(path: Path, rows: list[dict[str, object]], header: list[str] = HEADER) -> Path:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=header, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def run(argv: list[str]) -> int:
    try:
        code = elo_538_check.main(argv)
    except SystemExit as exc:
        code = exc.code
    return int(code or 0)


def test_rows_generated_from_elo_py_match_4_of_4_and_exit_0(tmp_path, capsys):
    path = write_csv(tmp_path / "nbaallelo.csv", four_games())
    code = run([str(path)])
    out = capsys.readouterr().out
    assert code == 0, out
    assert "elo_n matched within 0.1: 4 of 4 (100.0%)" in out
    assert "forecast matched within 0.001: 4 of 4" in out
    assert hashlib.sha256(path.read_bytes()).hexdigest() in out


def test_one_row_off_by_half_a_point_matches_3_of_4_and_exits_1(tmp_path, capsys):
    rows = four_games()
    rows[2]["elo_n"] = f"{float(str(rows[2]['elo_n'])) + 0.5:.4f}"  # game 2's _iscopy 0 row
    path = write_csv(tmp_path / "nbaallelo.csv", rows)
    code = run([str(path)])
    out = capsys.readouterr().out
    assert "elo_n matched within 0.1: 3 of 4 (75.0%)" in out
    assert code == 1, out


def test_a_neutral_row_uses_no_home_advantage(tmp_path, capsys):
    # DDD 1550 v AAA 1500 at N: with H = 0 elo_n = 1550 + 8.5522 (the neutral worked example);
    # with H = 100 it would be 1550 + 20 * M * (1 - 0.7034), about 1556.0, off by more than 0.1.
    neutral = game_rows(1, 2010, "DDD", "AAA", 120, 110, 1550.0, 1500.0, "N")
    path = write_csv(tmp_path / "neutral.csv", neutral)
    assert run([str(path)]) == 0
    out = capsys.readouterr().out
    assert "elo_n matched within 0.1: 1 of 1 (100.0%)" in out
    assert "forecast matched within 0.001: 1 of 1" in out

    # The same N row written as if it had home advantage does not match.
    as_home = game_rows(1, 2010, "DDD", "AAA", 120, 110, 1550.0, 1500.0, "H")
    for row in as_home:
        row["game_location"] = "N"
    path = write_csv(tmp_path / "neutral_wrong.csv", as_home)
    assert run([str(path)]) == 1
    assert "elo_n matched within 0.1: 0 of 1 (0.0%)" in capsys.readouterr().out


def test_a_header_without_forecast_exits_2_naming_it(tmp_path, capsys):
    header = [c for c in HEADER if c != "forecast"]
    path = write_csv(tmp_path / "nbaallelo.csv", four_games(), header)
    assert run([str(path)]) == 2
    captured = capsys.readouterr()
    assert "forecast" in captured.out + captured.err


def test_every_missing_column_is_named(tmp_path, capsys):
    header = [c for c in HEADER if c not in ("forecast", "opp_elo_i")]
    path = write_csv(tmp_path / "nbaallelo.csv", four_games(), header)
    assert run([str(path)]) == 2
    captured = capsys.readouterr()
    assert "forecast" in captured.out + captured.err
    assert "opp_elo_i" in captured.out + captured.err


def test_copy_rows_and_out_of_range_years_are_not_counted(tmp_path, capsys):
    rows = four_games()
    # A copy row that would not match.
    rows[1]["elo_n"] = "9999.0000"
    # Games outside the default 2004-2015 range, with wrong elo_n.
    for year_id, order in ((2003, 5), (2016, 6)):
        outside = game_rows(order, year_id, "EEE", "FFF", 100, 90, 1500.0, 1500.0, "H")
        outside[0]["elo_n"] = "9999.0000"
        rows += outside
    path = write_csv(tmp_path / "nbaallelo.csv", rows)
    code = run([str(path)])
    out = capsys.readouterr().out
    assert "elo_n matched within 0.1: 4 of 4 (100.0%)" in out
    assert code == 0, out


def test_from_year_and_to_year_select_the_range(tmp_path, capsys):
    rows = four_games(2010)
    late = game_rows(5, 2016, "EEE", "FFF", 100, 90, 1500.0, 1500.0, "H")
    late[0]["elo_n"] = "9999.0000"
    rows += late
    path = write_csv(tmp_path / "nbaallelo.csv", rows)
    assert run([str(path), "--from-year", "2016", "--to-year", "2016"]) == 1
    assert "elo_n matched within 0.1: 0 of 1 (0.0%)" in capsys.readouterr().out
    assert run([str(path), "--from-year", "2010", "--to-year", "2010"]) == 0
    assert "elo_n matched within 0.1: 4 of 4 (100.0%)" in capsys.readouterr().out


def test_the_script_uses_elo_py_and_the_standard_library_only():
    source = SCRIPT.read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module)
        elif isinstance(node, ast.Import):
            imported.update(a.name for a in node.names)
    for module in imported:
        top = module.split(".")[0]
        assert (
            top in sys.stdlib_module_names
            or module.startswith("app.predictions.forecasting")
            or (top == "__future__")
        ), module
    assert any(m.startswith("app.predictions.forecasting") for m in imported)
    assert "csv" in imported
    assert "home_rating_change" in source
    assert "win_probability" in source
