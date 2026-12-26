"""Tests for `app.events.service.rating_games` (RATINGS-001).

The one read the Fanwire Rating uses: every completed game of a season or
later that has played lines, by (date, nba_game_id), each with its played
lines (a line with minutes), in a fixed number of SQL statements whatever the
number of games. Spec: .ai/tasks/RATINGS-001/.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import event

from app.db import Base, make_engine, make_session_factory
from app.events.models import Game, Player, PlayerGameStats, Team
from app.events.service import RatingGame, RatingLine, rating_games
from tests.clear_tables import clear_tables

STATS = (
    "field_goals_made",
    "field_goals_attempted",
    "three_pointers_made",
    "three_pointers_attempted",
    "free_throws_made",
    "free_throws_attempted",
    "offensive_rebounds",
    "defensive_rebounds",
    "rebounds",
    "assists",
    "steals",
    "blocks",
    "turnovers",
    "personal_fouls",
    "points",
)


@pytest.fixture()
def session(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    with make_session_factory(engine)() as session:
        yield session
    clear_tables(engine)
    engine.dispose()


_ids = iter(range(1, 100_000))


def _team(session, abbreviation: str) -> Team:
    team = Team(
        nba_team_id=next(_ids),
        name=abbreviation,
        abbreviation=abbreviation,
        conference="East",
        division="Atlantic",
    )
    session.add(team)
    session.flush()
    return team


def _player(session) -> Player:
    player = Player(nba_person_id=next(_ids), first_name="P", last_name="X")
    session.add(player)
    session.flush()
    return player


def _game(session, home, away, *, nba_game_id, date, season, scores=(100, 90), game_type="regular"):
    game = Game(
        nba_game_id=nba_game_id,
        home_team_id=home.id,
        away_team_id=away.id,
        date=date,
        season=season,
        home_score=scores[0],
        away_score=scores[1],
        game_type=game_type,
    )
    session.add(game)
    session.flush()
    return game


def _line(session, game, team, player, *, seconds=600, plus_minus=None, **stats):
    values = dict.fromkeys(STATS, 0)
    values.update(stats)
    session.add(
        PlayerGameStats(
            game_id=game.id,
            team_id=team.id,
            player_id=player.id,
            starter=False,
            seconds_played=seconds,
            plus_minus=plus_minus,
            **values,
        )
    )


def test_a_game_carries_its_fields_and_its_played_lines(session):
    home, away = _team(session, "AAA"), _team(session, "BBB")
    p1, p2 = _player(session), _player(session)
    game = _game(
        session,
        home,
        away,
        nba_game_id=1,
        date=datetime(1985, 11, 2, 20),
        season="1985-86",
        scores=(101, 99),
        game_type="playoffs",
    )
    _line(
        session,
        game,
        home,
        p1,
        seconds=1800,
        plus_minus=None,
        field_goals_made=4,
        field_goals_attempted=9,
        three_pointers_made=1,
        three_pointers_attempted=2,
        free_throws_made=3,
        free_throws_attempted=4,
        offensive_rebounds=1,
        defensive_rebounds=5,
        rebounds=6,
        assists=7,
        steals=2,
        blocks=1,
        turnovers=3,
        personal_fouls=4,
        points=12,
    )
    _line(session, game, away, p2, seconds=900, plus_minus=-3)
    session.commit()

    (rated,) = rating_games(session, "1979-80")

    assert isinstance(rated, RatingGame)
    assert (rated.id, rated.nba_game_id) == (game.id, 1)
    assert rated.date == datetime(1985, 11, 2, 20)
    assert rated.season == "1985-86"
    assert rated.game_type == "playoffs"
    assert (rated.home_team_id, rated.away_team_id) == (home.id, away.id)
    assert (rated.home_score, rated.away_score) == (101, 99)
    by_player = {line.player_id: line for line in rated.lines}
    assert set(by_player) == {p1.id, p2.id}
    line = by_player[p1.id]
    assert isinstance(line, RatingLine)
    assert line.team_id == home.id
    assert line.seconds == 1800
    assert line.plus_minus is None
    assert (line.fgm, line.fga, line.tpm, line.tpa) == (4, 9, 1, 2)
    assert (line.ftm, line.fta, line.oreb, line.dreb) == (3, 4, 1, 5)
    assert (line.ast, line.stl, line.blk, line.tov, line.pf, line.pts) == (7, 2, 1, 3, 4, 12)
    assert by_player[p2.id].plus_minus == -3


def test_games_come_by_date_then_nba_game_id_from_the_given_season(session):
    home, away = _team(session, "AAA"), _team(session, "BBB")
    player = _player(session)
    plan = [
        (30, datetime(1990, 1, 2), "1989-90"),
        (20, datetime(1990, 1, 2), "1989-90"),
        (10, datetime(1990, 1, 1), "1989-90"),
        (40, datetime(1979, 11, 1), "1979-80"),
    ]
    for nba_game_id, date, season in plan:
        game = _game(session, home, away, nba_game_id=nba_game_id, date=date, season=season)
        _line(session, game, home, player)
    session.commit()

    assert [g.nba_game_id for g in rating_games(session, "1979-80")] == [40, 10, 20, 30]
    assert [g.nba_game_id for g in rating_games(session, "1989-90")] == [10, 20, 30]
    assert rating_games(session, "1990-91") == []


def test_only_completed_games_with_a_played_line_count(session):
    home, away = _team(session, "AAA"), _team(session, "BBB")
    player = _player(session)
    kept = _game(session, home, away, nba_game_id=1, date=datetime(2000, 1, 1), season="1999-00")
    _line(session, kept, home, player, seconds=600)
    _line(session, kept, away, _player(session), seconds=0)  # on the roster, never played
    no_score = _game(
        session,
        home,
        away,
        nba_game_id=2,
        date=datetime(2000, 1, 2),
        season="1999-00",
        scores=(0, 0),
    )
    _line(session, no_score, home, player)
    no_box = _game(session, home, away, nba_game_id=3, date=datetime(2000, 1, 3), season="1999-00")
    session.commit()
    assert no_box.id and no_score.id

    (only,) = rating_games(session, "1979-80")

    assert only.nba_game_id == 1
    assert len(only.lines) == 1  # the 0-second line is not a played line


def test_player_lines_use_a_server_cursor_with_bounded_batches(session):
    batches = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if "player_game_stats.player_id" in statement:
            batches.append(
                (getattr(cursor, "name", None), context.execution_options.get("yield_per"))
            )

    engine = session.get_bind()
    event.listen(engine, "before_cursor_execute", record)
    try:
        rating_games(session, "1979-80")
    finally:
        event.remove(engine, "before_cursor_execute", record)

    ((cursor_name, batch_size),) = batches
    assert cursor_name
    assert 0 < batch_size <= 5000


def test_the_statement_count_does_not_grow_with_the_games(session):
    home, away = _team(session, "AAA"), _team(session, "BBB")
    players = [_player(session) for _ in range(6)]
    for number in range(1, 13):
        game = _game(
            session,
            home,
            away,
            nba_game_id=number,
            date=datetime(2001, 1, number),
            season="2000-01",
        )
        for player in players:
            _line(session, game, home, player)
    session.commit()

    def count(from_season: str) -> int:
        statements: list[str] = []

        def record(conn, cursor, statement, *args):
            statements.append(statement)

        engine = session.get_bind()
        event.listen(engine, "before_cursor_execute", record)
        try:
            rating_games(session, from_season)
        finally:
            event.remove(engine, "before_cursor_execute", record)
        return len(statements)

    twelve = count("2000-01")
    # A later season with no games reads the same statements, or fewer.
    assert twelve <= 3
    assert count("2001-02") <= twelve
