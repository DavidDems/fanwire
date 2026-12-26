"""`app.ratings.service.refresh_ratings` (RATINGS-003): replay, diff, write.

One replay with the given params over `rating_games(session, "1979-80")`;
rows equal to the replay are left alone, changed rows updated, missing rows
inserted, absent rows deleted, in batched statements whose count does not grow
with the number of players. It never commits.
"""

from __future__ import annotations

import logging
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import event, select

from app.db import Base, make_engine, make_session_factory
from app.events.models import Game, PlayerGameStats
from app.events.service import rating_games
from app.ratings import params as params_module
from app.ratings.models import PlayerRating, PlayerSeasonRating, TeamSeasonRating
from app.ratings.params import STARTING_PARAMS
from app.ratings.replay import replay
from app.ratings.service import RatingsNotFittedError, refresh_ratings
from tests.clear_tables import clear_tables
from tests.events.players_support import add_game, add_line, add_player, add_team

SEASONS = ("1979-80", "1981-82", "1982-83")


@pytest.fixture()
def engine(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def session(engine):
    with make_session_factory(engine)() as session:
        yield session


def _world(session, *, players_per_team: int = 5) -> dict:
    """Two teams over three seasons, four games each, every player on court
    for 1,800 s with a few shots; the home team wins by growing margins."""
    home, away = add_team(session, "AAA"), add_team(session, "BBB")
    roster = {
        home.id: [add_player(session, "H", str(n)) for n in range(players_per_team)],
        away.id: [add_player(session, "A", str(n)) for n in range(players_per_team)],
    }
    games = []
    for s, season in enumerate(SEASONS):
        for g in range(4):
            game = add_game(
                session,
                home=home,
                away=away,
                when=date(1979 + s * 2, 11, 1 + g),
                season=season,
                home_score=100 + 3 * (g + 1),
                away_score=100,
            )
            games.append(game)
            for team, players in ((home, roster[home.id]), (away, roster[away.id])):
                for n, player in enumerate(players):
                    add_line(
                        session,
                        game=game,
                        team=team,
                        player=player,
                        seconds_played=1800,
                        field_goals_attempted=10 + n,
                        field_goals_made=4 + n % 3,
                        points=10 + 2 * n,
                        assists=n,
                    )
    session.commit()
    return {"home": home, "away": away, "roster": roster, "games": games}


def _expected(session):
    return replay(rating_games(session, "1979-80"), STARTING_PARAMS)


def _money(value: float) -> Decimal:
    return Decimal(str(round(value, 2)))


def test_the_first_refresh_inserts_a_row_per_player_per_player_season_and_per_team_season(session):
    world = _world(session)
    run = _expected(session)

    report = refresh_ratings(session, params=STARTING_PARAMS)

    assert report.players.inserted == 10
    assert report.player_seasons.inserted == 10 * 3
    assert report.team_seasons.inserted == 2 * 3
    assert (report.players.updated, report.players.deleted, report.players.unchanged) == (0, 0, 0)
    stored = {row.player_id: row for row in session.scalars(select(PlayerRating))}
    assert set(stored) == set(run.players)
    for player_id, points in run.players.items():
        last = points[-1]
        row = stored[player_id]
        assert row.rating == _money(last.rating)
        assert row.seconds_seen == last.seconds_seen
        assert row.provisional is last.provisional
        assert (row.last_nba_game_id, row.last_season) == (last.nba_game_id, last.season)
    team = {(r.team_id, r.season): r for r in session.scalars(select(TeamSeasonRating))}
    last_home = [p for p in run.teams[world["home"].id] if p.season == "1982-83"][-1]
    assert team[(world["home"].id, "1982-83")].rating == _money(last_home.rating)
    assert team[(world["home"].id, "1982-83")].games == 4


def test_a_players_season_row_holds_the_team_of_his_last_game_and_the_end_and_peak(session):
    world = _world(session)
    run = _expected(session)
    refresh_ratings(session, params=STARTING_PARAMS)
    player = world["roster"][world["home"].id][0]

    row = session.scalars(
        select(PlayerSeasonRating).where(
            PlayerSeasonRating.player_id == player.id, PlayerSeasonRating.season == "1981-82"
        )
    ).one()

    season = run.seasons[(player.id, "1981-82")]
    assert row.team_id == world["home"].id
    assert (row.end_rating, row.peak_rating) == (_money(season.end), _money(season.peak))
    assert row.seconds == 4 * 1800
    last = [p for p in run.players[player.id] if p.season == "1981-82"][-1]
    assert row.provisional is last.provisional


def test_all_time_peaks_count_from_1981_82_and_are_null_for_burn_in_only_players(session):
    world = _world(session)
    burn_in_only = add_player(session, "Only", "Burnin")
    game = world["games"][0]  # a 1979-80 game
    add_line(session, game=game, team=world["home"], player=burn_in_only, seconds_played=600)
    session.commit()

    refresh_ratings(session, params=STARTING_PARAMS)
    run = _expected(session)

    rows = {row.player_id: row for row in session.scalars(select(PlayerRating))}
    assert rows[burn_in_only.id].peak_rating is None
    assert rows[burn_in_only.id].peak_season is None
    regular = world["roster"][world["home"].id][0].id
    ranked = [
        (run.seasons[key].peak, key[1])
        for key in run.seasons
        if key[0] == regular and key[1] >= "1981-82"
    ]
    best = max(ranked)
    assert rows[regular].peak_rating == _money(best[0])
    assert rows[regular].peak_season == best[1]


def test_a_second_refresh_with_nothing_changed_writes_nothing(engine, session):
    _world(session)
    refresh_ratings(session, params=STARTING_PARAMS)
    session.commit()
    writes: list[str] = []

    def record(conn, cursor, statement, *rest):
        if statement.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE")):
            writes.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        report = refresh_ratings(session, params=STARTING_PARAMS)
    finally:
        event.remove(engine, "before_cursor_execute", record)

    assert writes == []
    assert report.players.unchanged == 10
    assert report.player_seasons.unchanged == 30
    assert report.team_seasons.unchanged == 6
    assert report.changed is False


def test_a_corrected_old_score_updates_rows_without_inserting_or_deleting(session):
    world = _world(session)
    refresh_ratings(session, params=STARTING_PARAMS)
    session.commit()
    before = {row.player_id: row.rating for row in session.scalars(select(PlayerRating))}

    first = session.get(Game, world["games"][0].id)
    first.home_score = 90  # a past result is corrected: every later rating moves
    session.commit()
    report = refresh_ratings(session, params=STARTING_PARAMS)

    assert report.players.updated > 0
    assert (report.players.inserted, report.players.deleted) == (0, 0)
    after = {row.player_id: row.rating for row in session.scalars(select(PlayerRating))}
    assert after != before
    assert report.changed is True


def test_a_new_player_is_inserted_and_a_player_with_no_remaining_games_is_deleted(session):
    world = _world(session)
    refresh_ratings(session, params=STARTING_PARAMS)
    session.commit()
    gone = world["roster"][world["home"].id][0]
    for line in session.scalars(
        select(PlayerGameStats).where(PlayerGameStats.player_id == gone.id)
    ):
        session.delete(line)
    rookie = add_player(session, "New", "Rookie")
    add_line(
        session, game=world["games"][-1], team=world["home"], player=rookie, seconds_played=900
    )
    session.commit()

    report = refresh_ratings(session, params=STARTING_PARAMS)

    ids = set(session.scalars(select(PlayerRating.player_id)))
    assert rookie.id in ids and gone.id not in ids
    assert report.players.inserted == 1 and report.players.deleted == 1
    assert report.player_seasons.deleted == 3  # his three seasons
    assert report.player_seasons.inserted == 1


def _statements_for(postgres_url: str, players_per_team: int) -> int:
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    try:
        with make_session_factory(engine)() as session:
            _world(session, players_per_team=players_per_team)
            statements: list[str] = []

            def record(conn, cursor, statement, *rest):
                statements.append(statement)

            event.listen(engine, "before_cursor_execute", record)
            try:
                refresh_ratings(session, params=STARTING_PARAMS)
            finally:
                event.remove(engine, "before_cursor_execute", record)
            return len(statements)
    finally:
        clear_tables(engine)
        engine.dispose()


def test_the_statement_count_does_not_grow_with_the_players(postgres_url):
    assert _statements_for(postgres_url, 3) == _statements_for(postgres_url, 12)


def test_it_does_not_commit(engine, session):
    _world(session)
    refresh_ratings(session, params=STARTING_PARAMS)
    session.rollback()

    assert session.scalars(select(PlayerRating)).all() == []


def test_the_report_logs_one_line_starting_fanwire_rating(session, caplog, monkeypatch):
    # Alembic's fileConfig, run by an earlier migration test, disables existing loggers.
    monkeypatch.setattr(logging.getLogger("app.ratings.service"), "disabled", False)
    _world(session)
    with caplog.at_level(logging.INFO, logger="app.ratings.service"):
        report = refresh_ratings(session, params=STARTING_PARAMS)

    lines = [r.getMessage() for r in caplog.records if r.getMessage().startswith("fanwire-rating:")]
    assert len(lines) == 1
    assert lines == [report.line()]
    assert "players" in lines[0]


def test_without_explicit_params_it_refuses_unfitted_constants(session, monkeypatch):
    _world(session)
    monkeypatch.setattr(params_module, "FITTED", False)

    with pytest.raises(RatingsNotFittedError):
        refresh_ratings(session)

    assert session.scalars(select(PlayerRating)).all() == []
