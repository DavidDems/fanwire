"""The runtime login can run the ratings step (RATINGS-003).

As `test_database_authority_predictions.py`: the real production migration
runner installs the grants, then `refresh_ratings` runs as `fanwire_runtime`.
It needs INSERT on first run, UPDATE when a past result is corrected and
DELETE when a player has no games left, on the three ratings tables, and only
read access to the events tables.
"""

from __future__ import annotations

from datetime import datetime

import pytest
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.orm import Session

from app import migrate
from app.events.models import Game, Player, PlayerGameStats, Team
from app.ratings.params import STARTING_PARAMS
from app.ratings.service import refresh_ratings

STATS = [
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
]


@pytest.fixture()
def engines(postgres_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    owner = create_engine(postgres_url)
    with owner.begin() as conn:
        conn.exec_driver_sql("DROP SCHEMA public CASCADE")
        conn.exec_driver_sql("CREATE SCHEMA public")
        conn.exec_driver_sql("CREATE ROLE fanwire_runtime LOGIN PASSWORD 'fixture-password'")
    runtime = create_engine(
        make_url(postgres_url).set(username="fanwire_runtime", password="fixture-password")
    )
    try:
        yield owner, runtime
    finally:
        runtime.dispose()
        with owner.begin() as conn:
            conn.exec_driver_sql("DROP OWNED BY fanwire_runtime")
            conn.exec_driver_sql("DROP ROLE fanwire_runtime")
        owner.dispose()


def _seed(owner) -> dict:
    with Session(owner) as session:
        home = Team(nba_team_id=1, name="H", abbreviation="HHH", conference="E", division="A")
        away = Team(nba_team_id=2, name="A", abbreviation="AAA", conference="W", division="P")
        session.add_all([home, away])
        players = [Player(nba_person_id=n + 1, first_name="P", last_name=str(n)) for n in range(4)]
        session.add_all(players)
        session.flush()
        game_ids = []
        for number, (day, hs) in enumerate(
            ((datetime(1985, 11, 1), 105), (datetime(1985, 11, 3), 99))
        ):
            game = Game(
                nba_game_id=100 + number,
                home_team_id=home.id,
                away_team_id=away.id,
                date=day,
                season="1985-86",
                home_score=hs,
                away_score=100,
                game_type="regular",
            )
            session.add(game)
            session.flush()
            game_ids.append(game.id)
            for index, player in enumerate(players):
                team = home if index < 2 else away
                session.add(
                    PlayerGameStats(
                        game_id=game.id,
                        team_id=team.id,
                        player_id=player.id,
                        starter=False,
                        seconds_played=1800,
                        plus_minus=None,
                        **{**dict.fromkeys(STATS, 0), "field_goals_attempted": 10 + index},
                    )
                )
        session.commit()
        return {"games": game_ids, "players": [p.id for p in players]}


def _refresh(runtime):
    with Session(runtime) as session:
        assert session.scalar(text("SELECT current_user")) == "fanwire_runtime"
        report = refresh_ratings(session, params=STARTING_PARAMS)
        session.commit()
    return report


def test_the_runtime_login_inserts_updates_and_deletes_the_ratings(engines):
    owner, runtime = engines
    migrate.handler({}, None)
    seeded = _seed(owner)

    first = _refresh(runtime)
    assert first.players.inserted == 4

    with owner.begin() as conn:  # a past result is corrected
        conn.execute(
            text("UPDATE games SET home_score = 80 WHERE id = :id"), {"id": seeded["games"][0]}
        )
    second = _refresh(runtime)
    assert second.players.updated > 0

    with owner.begin() as conn:  # a player loses every game
        conn.execute(
            text("DELETE FROM player_game_stats WHERE player_id = :id"),
            {"id": seeded["players"][0]},
        )
    third = _refresh(runtime)
    assert third.players.deleted == 1
    with owner.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM player_ratings")).scalar_one() == 3


def test_the_runtime_login_cannot_update_players_so_the_ratings_grant_is_specific(engines):
    _, runtime = engines
    migrate.handler({}, None)
    with Session(runtime) as session, pytest.raises(Exception, match="permission denied"):
        session.execute(text("UPDATE players SET first_name = 'x'"))
