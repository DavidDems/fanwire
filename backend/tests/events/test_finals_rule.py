"""EVENTS-029: the last-series Finals rule.

The Kaggle Games.csv leaves `gameLabel` blank on every Playoffs row of 13
seasons, so the champion rule finds no "NBA Finals". For a season in which no
Playoffs game row has a gameLabel, the loader labels "NBA Finals" every stored
playoff game between the two teams of the season's last stored playoff game
(latest gameDateTimeEst, then highest game id). A season with any labelled
playoff row is left as the dataset has it. `SeasonReport.finals_labelled`
counts the games so labelled.

Data: tmp_path copies of the shared fixture with Games.csv rows appended.
1985-86 is blank-labelled: Boston beats Houston 4-2 in the Finals (ids
48500101-106, lower than the earlier rounds' ids, so id order is not what
decides), plus earlier-round games, a Boston-Houston regular-season game, and
two no-score playoff games dated after the Finals.
"""

from __future__ import annotations

import pytest
from sqlalchemy import select

from app.db import make_session_factory
from app.events import nba_history
from app.events.models import Game
from tests.clear_tables import clear_tables
from tests.events.floor_support import (
    BOSTON,
    HOUSTON,
    LAKERS_TEAM,
    SEATTLE_TEAM,
    append_games,
    copy_fixture,
    game_row,
)
from tests.events.players_support import make_client, make_players_engine

FINALS = "NBA Finals"
PHRASE = "NBA Finals labelled by the last-series rule: "

FINALS_IDS = [48500101, 48500102, 48500103, 48500104, 48500105, 48500106]
EARLY_IDS = [48500301, 48500302]
REGULAR_BOS_HOU = 28500200
NO_SCORE_BLANK = 48500401
NO_SCORE_ZERO = 48500402


@pytest.fixture()
def engine(postgres_url):
    engine = make_players_engine(postgres_url)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def session_factory(engine):
    return make_session_factory(engine)


def _finals_rows() -> list[dict[str, str]]:
    # Boston wins games 1, 2, 4 and 6; Houston 3 and 5 (4-2). 2-2-1-1-1.
    homes = [BOSTON, BOSTON, HOUSTON, HOUSTON, BOSTON, HOUSTON]
    boston_won = [True, True, False, True, False, True]
    rows = []
    for n, (game_id, home, won) in enumerate(zip(FINALS_IDS, homes, boston_won, strict=True)):
        away = HOUSTON if home is BOSTON else BOSTON
        home_won = won == (home is BOSTON)
        scores = (100, 90) if home_won else (90, 100)
        rows.append(
            game_row(
                game_id, f"1986-06-{2 + n:02d} 20:00:00", home, away, scores, game_type="Playoffs"
            )
        )
    return rows


def _season_1985_rows() -> list[dict[str, str]]:
    return [
        *_finals_rows(),
        # Earlier rounds: later ids than the Finals, earlier dates.
        game_row(
            EARLY_IDS[0],
            "1986-04-20 20:00:00",
            LAKERS_TEAM,
            SEATTLE_TEAM,
            (110, 100),
            game_type="Playoffs",
        ),
        game_row(
            EARLY_IDS[1],
            "1986-04-22 20:00:00",
            SEATTLE_TEAM,
            LAKERS_TEAM,
            (99, 101),
            game_type="Playoffs",
        ),
        # The same two teams in the regular season.
        game_row(
            REGULAR_BOS_HOU,
            "1986-01-15 20:00:00",
            BOSTON,
            HOUSTON,
            (105, 100),
            game_type="Regular Season",
        ),
        # Playoff rows dated after the Finals that the loader does not store.
        game_row(
            NO_SCORE_BLANK,
            "1986-07-01 20:00:00",
            LAKERS_TEAM,
            SEATTLE_TEAM,
            None,
            game_type="Playoffs",
        ),
        game_row(
            NO_SCORE_ZERO, "1986-07-02 20:00:00", BOSTON, LAKERS_TEAM, (0, 0), game_type="Playoffs"
        ),
    ]


def _load(session_factory, data_dir):
    with session_factory() as session:
        return nba_history.load_nba_history(session, data_dir)


def _labels(session_factory) -> dict[int, str | None]:
    with session_factory() as session:
        return {g.nba_game_id: g.label for g in session.scalars(select(Game))}


@pytest.fixture()
def blank_1985(tmp_path):
    data_dir = copy_fixture(tmp_path)
    append_games(data_dir, _season_1985_rows())
    return data_dir


def test_a_blank_season_labels_the_last_series_games_and_reports_the_count(
    session_factory, blank_1985
):
    report = _load(session_factory, blank_1985)

    season = report.seasons["1985-86"]
    assert season.finals_labelled == 6
    assert PHRASE + "6" in season.line()
    labels = _labels(session_factory)
    assert {i: labels[i] for i in FINALS_IDS} == dict.fromkeys(FINALS_IDS, FINALS)


def test_only_the_last_pairs_playoff_games_are_labelled(session_factory, blank_1985):
    _load(session_factory, blank_1985)

    labels = _labels(session_factory)
    for early in EARLY_IDS:
        assert labels[early] is None
    assert sorted(i for i, label in labels.items() if label == FINALS and i // 10**6 == 48) == (
        FINALS_IDS
    )


def test_regular_season_games_between_the_finals_teams_are_not_labelled(
    session_factory, blank_1985
):
    report = _load(session_factory, blank_1985)

    assert report.seasons["1985-86"].finals_labelled == 6
    labels = _labels(session_factory)
    assert REGULAR_BOS_HOU in labels
    assert labels[REGULAR_BOS_HOU] is None
    assert labels[28500123] is None  # the fixture's own 1985-86 game


def test_a_no_score_playoff_game_is_not_the_last_game(session_factory, blank_1985):
    report = _load(session_factory, blank_1985)

    season = report.seasons["1985-86"]
    assert set(season.skipped_no_score) == {NO_SCORE_BLANK, NO_SCORE_ZERO}
    # Had either been "the last game", Lakers/Seattle or Boston/Lakers would
    # have been labelled instead of Boston/Houston.
    assert season.finals_labelled == 6
    labels = _labels(session_factory)
    assert labels[FINALS_IDS[-1]] == FINALS
    assert labels[EARLY_IDS[0]] is None and labels[EARLY_IDS[1]] is None


def test_the_champion_endpoint_names_the_winner_of_a_blank_season(session_factory, blank_1985):
    _load(session_factory, blank_1985)

    response = make_client(session_factory).get("/events/seasons/1985-86/champion")

    assert response.status_code == 200, response.text
    body = response.json()
    assert (body["champion"]["name"], body["champion"]["abbreviation"]) == ("Boston Celtics", "BOS")
    assert body["runner_up"]["name"] == "Houston Rockets"
    assert body["result"] == "4-2"


def test_a_second_load_stores_nothing_new_and_conflicts_with_nothing(session_factory, blank_1985):
    _load(session_factory, blank_1985)
    before = _labels(session_factory)

    report = _load(session_factory, blank_1985)

    season = report.seasons["1985-86"]
    assert season.games_loaded == 0
    assert season.games_conflicting == ()
    assert _labels(session_factory) == before
    assert before[FINALS_IDS[0]] == FINALS


def test_one_labelled_playoff_row_leaves_the_season_as_the_dataset_has_it(
    session_factory, tmp_path
):
    data_dir = copy_fixture(tmp_path)
    rows = [
        game_row(
            48600001,
            "1987-04-25 20:00:00",
            BOSTON,
            SEATTLE_TEAM,
            (100, 90),
            game_type="Playoffs",
            label="East - First Round",
        ),
        game_row(
            48600002,
            "1987-04-27 20:00:00",
            SEATTLE_TEAM,
            BOSTON,
            (90, 95),
            game_type="Playoffs",
            label="East - First Round",
        ),
        game_row(
            48600110,
            "1987-06-05 20:00:00",
            LAKERS_TEAM,
            HOUSTON,
            (110, 100),
            game_type="Playoffs",
            label=FINALS,
        ),
        # The last stored game, unlabelled: the rule would pick this pair.
        game_row(
            48600111, "1987-06-08 20:00:00", HOUSTON, LAKERS_TEAM, (95, 99), game_type="Playoffs"
        ),
    ]
    append_games(data_dir, rows)

    report = _load(session_factory, data_dir)

    season = report.seasons["1986-87"]
    assert season.finals_labelled == 0
    assert PHRASE not in season.line()
    labels = _labels(session_factory)
    assert labels[48600111] is None
    assert labels[48600110] == FINALS
    assert labels[48600001] == labels[48600002] == "East - First Round"
    assert sum(1 for i, label in labels.items() if 48600000 < i < 48700000 and label == FINALS) == 1


def test_the_last_game_ties_on_date_break_to_the_highest_game_id(session_factory, tmp_path):
    data_dir = copy_fixture(tmp_path)
    when = "1988-06-10 20:00:00"
    rows = [
        game_row(48700201, "1988-06-01 20:00:00", BOSTON, HOUSTON, (100, 90), game_type="Playoffs"),
        game_row(48700210, when, BOSTON, HOUSTON, (100, 90), game_type="Playoffs"),
        game_row(48700211, when, LAKERS_TEAM, SEATTLE_TEAM, (100, 90), game_type="Playoffs"),
        game_row(
            48700202,
            "1988-06-03 20:00:00",
            LAKERS_TEAM,
            SEATTLE_TEAM,
            (90, 95),
            game_type="Playoffs",
        ),
    ]
    append_games(data_dir, rows)

    report = _load(session_factory, data_dir)

    assert report.seasons["1987-88"].finals_labelled == 2
    labels = _labels(session_factory)
    assert [labels[i] for i in (48700202, 48700211)] == [FINALS, FINALS]
    assert labels[48700210] is None and labels[48700201] is None


def test_a_season_without_playoff_games_reports_zero(session_factory, blank_1985):
    report = _load(session_factory, blank_1985)

    for name, season in report.seasons.items():
        if name != "1985-86":
            assert season.finals_labelled == 0, name
            assert PHRASE not in season.line(), name
