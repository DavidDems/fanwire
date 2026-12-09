"""FRONTEND-080: GET /predictions/seasons/{season}/ratings, each team's Elo.

The featured model's (the one GET /predictions/model reports) latest rating
per team in one season: for each team with a team_ratings row of that model
in that season, `rating` is the `rating_after` of its latest row, by
game_date then nba_game_id, rounded to a whole number. The body is
{model_key, season, teams: [{team_id, rating}]}. A season with no rows, or
no featured model, answers 200 with `teams: []`; `model_key` is null with no
featured model. Behind the router's require_predictions_enabled like every
predictions route (404 when off). One statement for the ratings whatever the
number of teams: the request's count is the same for 2 teams and for 8.

The order of `teams` is not part of the contract: the tests compare them as
a mapping from team id to rating.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

from app.db import make_session_factory
from app.dependencies import get_session, get_settings
from app.main import app
from app.predictions import models
from app.settings import Settings
from tests.predictions import record_support, support

SEASON = "2023-24"
OTHER_SEASON = "2024-25"


def _url(season: str = SEASON) -> str:
    return f"/predictions/seasons/{season}/ratings"


def _rate(
    engine,
    *,
    model_id: int,
    team_id: int,
    nba_game_id: int,
    game_date: date,
    after: str,
    season: str = SEASON,
    before: str = "1500.00",
) -> None:
    """One team_ratings row: the team's rating before and after one game."""
    with make_session_factory(engine)() as session:
        session.add(
            models.TeamRating(
                model_id=model_id,
                team_id=team_id,
                nba_game_id=nba_game_id,
                game_date=game_date,
                season=season,
                rating_before=Decimal(before),
                rating_after=Decimal(after),
            )
        )
        session.commit()


def _ratings(api, season: str = SEASON) -> dict:
    response = api.get(_url(season))
    assert response.status_code == 200, response.text
    return response.json()


def _by_team(body: dict) -> dict[int, int]:
    teams = body["teams"]
    by_team = {entry["team_id"]: entry["rating"] for entry in teams}
    assert len(by_team) == len(teams), f"a team listed twice: {teams}"
    return by_team


# ------------------------------------------------------------------ the body


def test_the_body_names_the_featured_model_and_the_season(reads_world, reads_api):
    _rate(
        reads_world.engine,
        model_id=reads_world.model_id,
        team_id=reads_world.home,
        nba_game_id=22300001,
        game_date=date(2023, 10, 24),
        after="1520.00",
    )
    body = _ratings(reads_api)
    assert set(body) == {"model_key", "season", "teams"}
    assert body["model_key"] == "elo-v1"
    assert body["season"] == SEASON
    assert body["teams"] == [{"team_id": reads_world.home, "rating": 1520}]


def test_each_teams_rating_is_its_latest_row_across_two_games(reads_world, reads_api):
    engine, model = reads_world.engine, reads_world.model_id
    # Home: the later game (by date) wins, though its game id is the smaller.
    _rate(
        engine,
        model_id=model,
        team_id=reads_world.home,
        nba_game_id=22300090,
        game_date=date(2023, 11, 1),
        after="1540.00",
    )
    _rate(
        engine,
        model_id=model,
        team_id=reads_world.home,
        nba_game_id=22300010,
        game_date=date(2024, 2, 1),
        after="1561.00",
    )
    # Away: two rows on one date, so the larger nba_game_id is the latest.
    _rate(
        engine,
        model_id=model,
        team_id=reads_world.away,
        nba_game_id=22300200,
        game_date=date(2024, 1, 5),
        after="1470.00",
    )
    _rate(
        engine,
        model_id=model,
        team_id=reads_world.away,
        nba_game_id=22300201,
        game_date=date(2024, 1, 5),
        after="1458.00",
    )
    assert _by_team(_ratings(reads_api)) == {reads_world.home: 1561, reads_world.away: 1458}


@pytest.mark.parametrize(
    ("stored", "shown"),
    [("1612.49", 1612), ("1487.51", 1488), ("1500.00", 1500), ("1399.60", 1400)],
)
def test_the_rating_is_rounded_to_a_whole_number(reads_world, reads_api, stored, shown):
    _rate(
        reads_world.engine,
        model_id=reads_world.model_id,
        team_id=reads_world.home,
        nba_game_id=22300001,
        game_date=date(2023, 10, 24),
        after=stored,
    )
    (entry,) = _ratings(reads_api)["teams"]
    assert entry["rating"] == shown
    assert isinstance(entry["rating"], int)


def test_two_seasons_are_kept_apart(reads_world, reads_api):
    engine, model = reads_world.engine, reads_world.model_id
    _rate(
        engine,
        model_id=model,
        team_id=reads_world.home,
        nba_game_id=22300050,
        game_date=date(2024, 4, 14),
        after="1650.00",
    )
    # The next season's rows are later, and never this season's rating.
    _rate(
        engine,
        model_id=model,
        team_id=reads_world.home,
        nba_game_id=22400003,
        game_date=date(2024, 10, 22),
        after="1601.00",
        season=OTHER_SEASON,
    )
    _rate(
        engine,
        model_id=model,
        team_id=reads_world.away,
        nba_game_id=22400003,
        game_date=date(2024, 10, 22),
        after="1399.00",
        season=OTHER_SEASON,
    )
    assert _by_team(_ratings(reads_api, SEASON)) == {reads_world.home: 1650}
    other = _ratings(reads_api, OTHER_SEASON)
    assert other["season"] == OTHER_SEASON
    assert _by_team(other) == {reads_world.home: 1601, reads_world.away: 1399}


def test_another_models_rows_are_ignored(reads_world, reads_api):
    engine = reads_world.engine
    other = support.add_model(engine, "elo-old", featured=False)
    _rate(
        engine,
        model_id=reads_world.model_id,
        team_id=reads_world.home,
        nba_game_id=22300001,
        game_date=date(2023, 10, 24),
        after="1530.00",
    )
    # The other model's row is later, and the away team has only its rows.
    _rate(
        engine,
        model_id=other,
        team_id=reads_world.home,
        nba_game_id=22300099,
        game_date=date(2024, 3, 1),
        after="1700.00",
    )
    _rate(
        engine,
        model_id=other,
        team_id=reads_world.away,
        nba_game_id=22300099,
        game_date=date(2024, 3, 1),
        after="1300.00",
    )
    body = _ratings(reads_api)
    assert body["model_key"] == "elo-v1"
    assert _by_team(body) == {reads_world.home: 1530}


# --------------------------------------------------------------- the empties


def test_a_season_without_rows_answers_no_teams(reads_world, reads_api):
    _rate(
        reads_world.engine,
        model_id=reads_world.model_id,
        team_id=reads_world.home,
        nba_game_id=22300001,
        game_date=date(2023, 10, 24),
        after="1520.00",
    )
    assert _ratings(reads_api, "2019-20") == {
        "model_key": "elo-v1",
        "season": "2019-20",
        "teams": [],
    }


def test_no_featured_model_answers_a_null_key_and_no_teams(reads_world, reads_api):
    engine = reads_world.engine
    _rate(
        engine,
        model_id=reads_world.model_id,
        team_id=reads_world.home,
        nba_game_id=22300001,
        game_date=date(2023, 10, 24),
        after="1520.00",
    )
    record_support.unfeature(engine, reads_world.model_id)
    other = support.add_model(engine, "elo-old", featured=False)
    _rate(
        engine,
        model_id=other,
        team_id=reads_world.away,
        nba_game_id=22300001,
        game_date=date(2023, 10, 24),
        after="1480.00",
    )
    assert _ratings(reads_api) == {"model_key": None, "season": SEASON, "teams": []}


@pytest.mark.parametrize("season", ["2023", "2023-2024", "23-24", "latest"])
def test_a_malformed_season_is_422(reads_world, reads_api, season):
    assert reads_api.get(_url(season)).status_code == 422


# ----------------------------------------------------------------- the switch


@pytest.fixture()
def switched_off() -> Iterator[list[str]]:
    """PREDICTIONS_ENABLED off; get_session records a call if anything
    resolves it."""
    saved = dict(app.dependency_overrides)
    calls: list[str] = []
    settings = Settings(
        database_url="postgresql+psycopg://unused", _env_file=None, predictions_enabled=False
    )

    def _no_session():
        calls.append("get_session")
        yield None

    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_session] = _no_session
    try:
        yield calls
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved)


def test_the_route_is_404_while_predictions_are_off(switched_off):
    response = TestClient(app).get(_url())
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}
    assert switched_off == []


# ----------------------------------------------------------- statement count


def _season_for(world, team_ids: list[int], *, games: int) -> None:
    """`games` rated games for each team in SEASON, under the featured model."""
    for index, team_id in enumerate(team_ids):
        for game in range(games):
            _rate(
                world.engine,
                model_id=world.model_id,
                team_id=team_id,
                nba_game_id=22300000 + game * 100 + index,
                game_date=date(2023, 11, 1 + game),
                after=f"{1450 + index * 10 + game}.25",
            )


def test_the_same_statements_for_2_teams_and_for_8(reads_world, reads_api):
    engine = reads_world.engine
    two = [reads_world.home, reads_world.away]
    _season_for(reads_world, two, games=3)
    small, small_count = reads_api.count(_url())
    assert small.status_code == 200, small.text
    assert len(small.json()["teams"]) == 2

    more = [support.add_team(engine, 1610612700 + n, f"Team {n}", f"T{n:02d}") for n in range(6)]
    _season_for(reads_world, more, games=3)
    large, large_count = reads_api.count(_url())
    assert large.status_code == 200, large.text
    assert len(large.json()["teams"]) == 8

    assert large_count == small_count
    # The featured model and its ratings: at most one statement each.
    assert small_count <= 2
