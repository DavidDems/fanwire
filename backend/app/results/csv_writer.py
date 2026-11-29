"""The season's four Kaggle-shaped CSVs, rebuilt from the raw store
(EVENTS-019, ADR 0047).

The files are a pure function of the store: write_season reads every stored
record and writes Games.csv, TeamStatistics.csv, PlayerStatistics.csv,
Players.csv and a byte-for-byte copy of the season's schedule file, so two
runs over one store give byte-equal files, whatever order the store's files
were written in. The headers are the Kaggle files' own (the fixture's,
column for column), so app.events.nba_history.load_nba_history reads them
unchanged. What the scraper knows is filled (teams, score, tip-off, the
schedule row's copy fields and, when they add up, the line score); every
other column is blank. The player files are the header line only: the loader
needs all four files.

Format: UTF-8 without BOM, LF line endings, minimal quoting, integers
without a decimal point, gameDateTimeEst the API's datetime in
America/New_York as "%Y-%m-%d %H:%M:%S". Each file goes through a temporary
file and os.replace.
"""

from __future__ import annotations

import csv
import io
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from app.results.ids import nba_team_id
from app.results.source import ApiGame, parse_game
from app.results.store import RawStore, write_atomically

_EASTERN = ZoneInfo("America/New_York")
_EST_FORMAT = "%Y-%m-%d %H:%M:%S"
_QUARTERS = ("q1Points", "q2Points", "q3Points", "q4Points")

GAMES_HEADER: tuple[str, ...] = (
    "gameId", "gameDateTimeEst", "hometeamCity", "hometeamName", "hometeamId", "awayteamCity",
    "awayteamName", "awayteamId", "homeScore", "awayScore", "winner", "gameType", "gameSubtype",
    "gameLabel", "gameSubLabel", "seriesGameNumber", "attendance", "arenaId", "arenaName",
    "arenaCity", "arenaState", "officials", "gameDate",
)  # fmt: skip

TEAM_STATS_HEADER: tuple[str, ...] = (
    "gameId", "gameDateTimeEst", "teamCity", "teamName", "teamId", "opponentTeamCity",
    "opponentTeamName", "opponentTeamId", "home", "win", "teamScore", "opponentScore", "assists",
    "blocks", "steals", "fieldGoalsAttempted", "fieldGoalsMade", "fieldGoalsPercentage",
    "threePointersAttempted", "threePointersMade", "threePointersPercentage",
    "freeThrowsAttempted", "freeThrowsMade", "freeThrowsPercentage", "reboundsDefensive",
    "reboundsOffensive", "reboundsTotal", "foulsPersonal", "turnovers", "plusMinusPoints",
    "numMinutes", "q1Points", "q2Points", "q3Points", "q4Points", "benchPoints", "biggestLead",
    "biggestScoringRun", "leadChanges", "pointsFastBreak", "pointsFromTurnovers",
    "pointsInThePaint", "pointsSecondChance", "timesTied", "timeoutsRemaining", "seasonWins",
    "seasonLosses", "coachId", "gameType", "gameLabel", "gameSubLabel", "seriesGameNumber",
    "seed", "reboundsTeam", "turnoversTeam", "ot1Points", "ot2Points", "otAllPoints", "gameDate",
)  # fmt: skip

PLAYER_STATS_HEADER: tuple[str, ...] = (
    "firstName", "lastName", "personId", "gameId", "gameDateTimeEst", "playerteamCity",
    "playerteamName", "opponentteamCity", "opponentteamName", "gameType", "gameLabel",
    "gameSubLabel", "seriesGameNumber", "win", "home", "numMinutes", "points", "assists",
    "blocks", "steals", "fieldGoalsAttempted", "fieldGoalsMade", "fieldGoalsPercentage",
    "threePointersAttempted", "threePointersMade", "threePointersPercentage",
    "freeThrowsAttempted", "freeThrowsMade", "freeThrowsPercentage", "reboundsDefensive",
    "reboundsOffensive", "reboundsTotal", "foulsPersonal", "turnovers", "plusMinusPoints",
    "playerteamId", "opponentteamId", "comment", "startingPosition", "gameDate",
)  # fmt: skip

PLAYERS_HEADER: tuple[str, ...] = (
    "personId", "firstName", "lastName", "birthDate", "school", "country", "heightInches",
    "bodyWeightLbs", "jersey", "guard", "forward", "center", "dleagueFlag", "nbaFlag",
    "gamesPlayedFlag", "draftYear", "draftRound", "draftNumber", "fromYear", "toYear",
)  # fmt: skip


def schedule_copy_name(season: str) -> str:
    """ "2026-27" -> "LeagueSchedule26_27.csv". The twin of
    app.events.schedule.schedule_file_name, which app.results may not import
    (app.events.schedule imports the models); keep the two in step."""
    start, end = season.split("-")
    return f"LeagueSchedule{start[2:]}_{end}.csv"


def write_season(store: RawStore, season: str, schedule_path: Path, out_dir: Path) -> list[Path]:
    """Write the season's five files into `out_dir` and return their paths."""
    games: list[dict[str, str]] = []
    team_stats: list[dict[str, str]] = []
    for record in store.records(season):
        game = parse_game(record["game"])
        if not game.is_final:
            raise ValueError(f"stored balldontlie game {game.id} is not final")
        games.append(_games_row(record, game))
        team_stats.extend(_team_rows(record, game))

    files = (
        ("Games.csv", _csv_bytes(GAMES_HEADER, games)),
        ("TeamStatistics.csv", _csv_bytes(TEAM_STATS_HEADER, team_stats)),
        ("PlayerStatistics.csv", _csv_bytes(PLAYER_STATS_HEADER, [])),
        ("Players.csv", _csv_bytes(PLAYERS_HEADER, [])),
        (schedule_copy_name(season), schedule_path.read_bytes()),
    )
    written = []
    for name, data in files:
        path = out_dir / name
        write_atomically(path, data)
        written.append(path)
    return written


def _csv_bytes(header: Sequence[str], rows: list[dict[str, str]]) -> bytes:
    text = io.StringIO()
    writer = csv.DictWriter(
        text, fieldnames=header, restval="", lineterminator="\n", quoting=csv.QUOTE_MINIMAL
    )
    writer.writeheader()
    writer.writerows(rows)
    return text.getvalue().encode("utf-8")


def _teams(record: dict[str, Any], game: ApiGame) -> tuple[int, int]:
    """The API's home and away teams as nba.com ids, which must be the
    matched schedule row's."""
    home = nba_team_id(*game.home_team)
    away = nba_team_id(*game.visitor_team)
    row = record["schedule_row"]
    if (home, away) != (row["home_nba_team_id"], row["away_nba_team_id"]):
        raise ValueError(
            f"stored balldontlie game {game.id}: teams {home}, {away} are not schedule row "
            f"{record['nba_game_id']}'s"
        )
    return home, away


def _game_date_time_est(game: ApiGame) -> str:
    return game.tip_off.astimezone(_EASTERN).strftime(_EST_FORMAT)


def _games_row(record: dict[str, Any], game: ApiGame) -> dict[str, str]:
    row = record["schedule_row"]
    home, away = _teams(record, game)
    if game.home_team_score == game.visitor_team_score:
        raise ValueError(f"stored balldontlie game {game.id} is a tie")
    winner = home if game.home_team_score > game.visitor_team_score else away
    return {
        "gameId": str(record["nba_game_id"]),
        "gameDateTimeEst": _game_date_time_est(game),
        "hometeamCity": row["home_team_city"],
        "hometeamName": row["home_team_name"],
        "hometeamId": str(home),
        "awayteamCity": row["away_team_city"],
        "awayteamName": row["away_team_name"],
        "awayteamId": str(away),
        "homeScore": str(game.home_team_score),
        "awayScore": str(game.visitor_team_score),
        "winner": str(winner),
        "gameLabel": row["game_label"],
        "gameSubLabel": row["game_sub_label"],
        "seriesGameNumber": row["series_game_number"],
        "arenaName": row["arena_name"],
        "arenaCity": row["arena_city"],
        "arenaState": row["arena_state"],
    }


def _team_rows(record: dict[str, Any], game: ApiGame) -> list[dict[str, str]]:
    """Two rows, home first."""
    row = record["schedule_row"]
    home, away = _teams(record, game)
    sides = (
        (row["home_team_city"], row["home_team_name"], home, game.home_team_score),
        (row["away_team_city"], row["away_team_name"], away, game.visitor_team_score),
    )
    line_scores = _line_scores(game)
    result = []
    for index, (city, name, team_id, score) in enumerate(sides):
        o_city, o_name, o_id, o_score = sides[1 - index]
        result.append(
            {
                "gameId": str(record["nba_game_id"]),
                "gameDateTimeEst": _game_date_time_est(game),
                "teamCity": city,
                "teamName": name,
                "teamId": str(team_id),
                "opponentTeamCity": o_city,
                "opponentTeamName": o_name,
                "opponentTeamId": str(o_id),
                "home": "1" if index == 0 else "0",
                "win": "1" if score > o_score else "0",
                "teamScore": str(score),
                "opponentScore": str(o_score),
                "gameLabel": row["game_label"],
                "gameSubLabel": row["game_sub_label"],
                "seriesGameNumber": row["series_game_number"],
                **line_scores[index],
            }
        )
    return result


def _line_scores(game: ApiGame) -> tuple[dict[str, str], dict[str, str]]:
    """Both teams' period columns, or neither's (all blank) unless all eight
    quarters are ints and each team's quarters and overtimes add up to its
    score. balldontlie stops at ot3, so a 4OT game fails the sum and is blank."""
    scored = (
        (game.periods("home"), game.home_team_score),
        (game.periods("visitor"), game.visitor_team_score),
    )
    if not all(
        all(points is not None for points in periods[:4])
        and sum(points for points in periods if points is not None) == score
        for periods, score in scored
    ):
        return {}, {}
    return _period_columns(scored[0][0]), _period_columns(scored[1][0])


def _period_columns(periods: tuple[int | None, ...]) -> dict[str, str]:
    columns = {column: str(points) for column, points in zip(_QUARTERS, periods[:4], strict=True)}
    ot1, ot2, ot3 = periods[4:]
    overtimes = [points for points in (ot1, ot2, ot3) if points is not None]
    columns["ot1Points"] = "" if ot1 is None else str(ot1)
    columns["ot2Points"] = "" if ot2 is None else str(ot2)
    columns["otAllPoints"] = str(sum(overtimes)) if overtimes else ""
    return columns
