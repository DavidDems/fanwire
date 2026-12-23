"""The replay (RATINGS-001): start rules, season boundary, determinism, no leakage."""

from __future__ import annotations

import dataclasses
import random

import pytest

from app.ratings import computation as c
from app.ratings.params import STARTING_PARAMS
from app.ratings.replay import RatingRun, Replayer, replay
from tests.ratings.support import five, game, line, random_game

PARAMS = dataclasses.replace(STARTING_PARAMS, weights={"pts": 0.1}, k=20.0, uncertainty_b=0.0)


def _pair(number, *, season="1979-80", scores=(100, 90), pts=0, home=10, away=20):
    return game(
        number,
        (home, five(home, home * 10, fga=20, pts=pts)),
        (away, five(away, away * 10, fga=20)),
        scores=scores,
        season=season,
    )


def test_the_boundary_moves_players_toward_1500_then_recentres_the_season_mean():
    ratings = {1: 1700.0, 2: 1500.0, 3: 1300.0}
    seconds = {1: 3000, 2: 1000}  # player 3 did not play last season
    params = dataclasses.replace(STARTING_PARAMS, carryover=0.5)
    out = c.season_boundary(ratings, seconds, params, target_spread=None)
    # carryover 0.5: 1600 and 1500; weighted mean (1600*3000+1500*1000)/4000
    # = 1575; every rating shifts by -75 (player 3 too).
    assert out[1] == pytest.approx(1525.0)
    assert out[2] == pytest.approx(1425.0)
    assert out[3] == pytest.approx(1225.0)


def test_the_boundary_rescales_to_the_target_spread_only_when_on():
    ratings = {1: 1700.0, 2: 1300.0}
    seconds = {1: 1000, 2: 1000}
    on = dataclasses.replace(STARTING_PARAMS, carryover=1.0, spread_rescale=True)
    off = dataclasses.replace(on, spread_rescale=False)
    scaled = c.season_boundary(ratings, seconds, on, target_spread=100.0)
    # carryover 1, mean 1500, sd 200 -> rescaled about 1500 to sd 100
    assert scaled[1] == pytest.approx(1600.0)
    assert scaled[2] == pytest.approx(1400.0)
    assert c.season_boundary(ratings, seconds, off, target_spread=100.0)[1] == pytest.approx(1700.0)
    assert c.weighted_spread(ratings, seconds) == pytest.approx(200.0)


def test_players_of_the_first_replayed_season_start_at_1500_and_later_ones_at_r0():
    params = dataclasses.replace(PARAMS, k=0.0, r0=1420.0)
    run = replay(
        [_pair(1), _pair(2, season="1980-81", home=30, away=40)],
        params,
    )
    assert run.players[100][0].rating == pytest.approx(1500.0)
    assert run.players[300][0].rating == pytest.approx(1420.0)


def test_a_home_win_by_more_than_expected_raises_the_home_lineup_and_lowers_the_away():
    run = replay([_pair(1, scores=(110, 90))], PARAMS)
    assert all(run.players[pid][0].rating > 1500 for pid in range(100, 105))
    assert all(run.players[pid][0].rating < 1500 for pid in range(200, 205))
    # zero-sum when both sides are equally rated and sized
    total = sum(points[0].rating - 1500 for points in run.players.values())
    assert total == pytest.approx(0.0, abs=1e-9)


def test_a_teams_rating_after_a_game_is_the_seconds_weighted_mean_of_its_lineup_after_it():
    run = replay([_pair(1, scores=(110, 90))], PARAMS)
    after = [run.players[pid][0].rating for pid in range(100, 105)]
    assert run.teams[10][0].rating == pytest.approx(sum(after) / 5)
    assert run.teams[10][0].nba_game_id == 1


def test_seconds_seen_and_the_provisional_flag_follow_the_players_minutes():
    params = dataclasses.replace(PARAMS, provisional_seconds=5000)
    run = replay([_pair(1), _pair(2)], params)
    first, second = run.players[100]
    assert (first.seconds_seen, first.provisional) == (2880, True)
    assert (second.seconds_seen, second.provisional) == (5760, False)


def test_season_end_and_peak_ratings():
    run = replay([_pair(1, scores=(120, 90)), _pair(2, scores=(80, 120))], PARAMS)
    ratings = [point.rating for point in run.players[100]]
    season = run.seasons[(100, "1979-80")]
    assert season.peak == pytest.approx(max(ratings))
    assert season.end == pytest.approx(ratings[-1])
    assert season.peak > season.end


def test_the_replay_is_deterministic_byte_for_byte():
    rng = random.Random(3)
    games = [
        random_game(rng, n, "1979-80" if n < 30 else "1980-81", (10 + n % 3, 20 + n % 2))
        for n in range(1, 60)
    ]
    first, second = replay(games, PARAMS), replay(games, PARAMS)
    assert isinstance(first, RatingRun)
    assert first == second
    assert repr(first) == repr(second)


def test_a_later_game_never_changes_an_earlier_games_numbers():
    rng = random.Random(11)
    games = [
        random_game(rng, n, "1979-80" if n < 20 else "1980-81", (10, 20)) for n in range(1, 41)
    ]
    short, full = replay(games[:25], PARAMS), replay(games, PARAMS)
    for player_id, points in short.players.items():
        assert full.players[player_id][: len(points)] == points


def test_games_replay_in_date_then_nba_game_id_order_whatever_the_input_order():
    games = [_pair(n, scores=(100 + n, 90)) for n in range(1, 8)]
    assert replay(list(reversed(games)), PARAMS) == replay(games, PARAMS)


def test_the_replayers_rating_for_a_returning_player_applies_the_boundary():
    replayer = Replayer(dataclasses.replace(PARAMS, carryover=0.5))
    replayer.step(_pair(1, scores=(120, 90)))
    last = replayer.run.players[100][-1].rating
    ratings = {pid: replayer.run.players[pid][-1].rating for pid in replayer.run.players}
    seconds = {pid: 2880 for pid in ratings}
    expected = c.season_boundary(ratings, seconds, replayer.params, target_spread=None)
    assert last == ratings[100]
    assert replayer.rating_of(100, "1980-81") == pytest.approx(expected[100])
    # asking never changes the state
    assert replayer.rating_of(100, "1979-80") == pytest.approx(last)
    assert replayer.run.players[100][-1].rating == last


def test_a_replay_without_detail_keeps_each_players_last_point_and_every_aggregate():
    rng = random.Random(21)
    games = [
        random_game(rng, n, "1979-80" if n < 20 else "1980-81", (10, 20)) for n in range(1, 41)
    ]
    full = replay(games, PARAMS)
    light = replay(games, PARAMS, detail=False)

    assert set(light.players) == set(full.players)
    for player_id, points in full.players.items():
        assert light.players[player_id] == [points[-1]]
    assert light.seasons == full.seasons
    assert light.teams == full.teams
    assert light.lineups == {}


def test_a_season_rating_holds_the_seconds_played_and_the_team_of_the_last_game():
    traded = [
        game(1, (10, [line(1, 10, 1200, fga=20)]), (20, [line(2, 20, 2400, fga=20)])),
        game(2, (10, [line(1, 10, 600, fga=20)]), (20, [line(2, 20, 2400, fga=20)])),
        game(3, (30, [line(1, 30, 900, fga=20)]), (20, [line(2, 20, 2400, fga=20)])),
    ]
    run = replay(traded, PARAMS)

    season = run.seasons[(1, "1979-80")]
    assert season.seconds == 1200 + 600 + 900
    assert season.team_id == 30
    # provisional: his seconds seen after his last game that season are still short
    assert season.provisional is True
    long = replay(traded, dataclasses.replace(PARAMS, provisional_seconds=100))
    assert long.seasons[(1, "1979-80")].provisional is False
