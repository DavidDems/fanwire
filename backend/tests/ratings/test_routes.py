"""The public /ratings routes (RATINGS-004): player lists, one player, teams, method.

Every route is public and read-only, answers with Cache-Control: public,
max-age=300 and takes a fixed number of SQL statements whatever the data's
size. Ratings are whole numbers on the wire (stored to two places).
"""

from __future__ import annotations

import dataclasses
import sys
import types
from pathlib import Path

import pytest
from sqlalchemy import event

from app.db import make_session_factory
from app.ratings import params as params_module
from app.ratings.params import STARTING_PARAMS
from tests.clear_tables import clear_tables
from tests.events.players_support import make_players_engine
from tests.ratings.routes_support import make_client, seed

RATINGS_APP_DIR = Path(__file__).resolve().parents[2] / "app" / "ratings"


@pytest.fixture()
def engine(postgres_url):
    engine = make_players_engine(postgres_url)
    yield engine
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def session_factory(engine):
    return make_session_factory(engine)


@pytest.fixture()
def client(session_factory):
    return make_client(session_factory)


@pytest.fixture()
def ids(session_factory):
    with session_factory() as session:
        return seed(session)


def _get(client, path: str, **params):
    response = client.get(path, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def _names(body) -> list[str]:
    return [row["name"] for row in body["items"]]


# --- GET /ratings/players ---------------------------------------------------


def test_current_ranks_players_of_the_latest_two_seasons_by_rating(client, ids):
    body = _get(client, "/ratings/players", scope="current")

    assert body["scope"] == "current"
    assert body["season"] == "2025-26"
    assert _names(body) == ["Star One", "Mid Two"]  # the rookie is provisional, Retired not current
    star = body["items"][0]
    assert star == {
        "rank": 1,
        "player_id": ids["star"],
        "name": "Star One",
        "rating": 1750,
        "team_id": ids["A"],
        "team_abbreviation": "OKC",
        "season": "2025-26",
        "seconds": 90_000,
        "provisional": False,
    }
    assert body["items"][1]["rating"] == 1601  # 1600.60 to a whole number
    assert body["total"] == 2


def test_current_can_include_provisional_players(client, ids):
    body = _get(client, "/ratings/players", scope="current", include_provisional="true")

    assert _names(body) == ["Star One", "Rookie Three", "Mid Two"]
    assert [row["rank"] for row in body["items"]] == [1, 2, 3]
    assert body["items"][1]["provisional"] is True


def test_season_ranks_the_seasons_end_ratings_with_the_era_team(client, ids):
    body = _get(client, "/ratings/players", scope="season", season="2024-25")

    assert _names(body) == ["Star One", "Mid Two"]
    assert [row["rating"] for row in body["items"]] == [1770, 1580]
    assert [row["team_abbreviation"] for row in body["items"]] == ["OKC", "BOS"]
    assert body["items"][0]["seconds"] == 3000  # the season's seconds
    assert body["season"] == "2024-25"


def test_an_old_season_names_the_team_as_it_was_then(client, ids):
    body = _get(client, "/ratings/players", scope="season", season="1985-86")

    assert [(r["name"], r["team_abbreviation"]) for r in body["items"]] == [("Retired Four", "SEA")]


def test_a_season_listing_hides_a_provisional_season_unless_asked(client, ids):
    shown = _get(client, "/ratings/players", scope="season", season="2025-26")
    assert "Rookie Three" not in _names(shown)
    both = _get(
        client, "/ratings/players", scope="season", season="2025-26", include_provisional="true"
    )
    assert "Rookie Three" in _names(both)


def test_all_time_ranks_peaks_with_the_peak_season_and_skips_burn_in_only_players(client, ids):
    body = _get(client, "/ratings/players", scope="all-time")

    assert _names(body) == ["Star One", "Retired Four", "Mid Two"]
    assert [row["rating"] for row in body["items"]] == [1791, 1720, 1620]
    assert [row["season"] for row in body["items"]] == ["2024-25", "1985-86", "2024-25"]
    assert body["items"][1]["team_abbreviation"] == "SEA"  # the peak season's team, by era
    assert body["season"] is None


def test_ties_share_a_rank_and_the_next_skips(client, session_factory):
    with session_factory() as session:
        seed(session)
        from sqlalchemy import update

        from app.ratings.models import PlayerRating

        session.execute(
            update(PlayerRating).where(PlayerRating.last_season == "2025-26").values(rating=1700)
        )
        session.commit()
    body = _get(client, "/ratings/players", scope="current", include_provisional="true")

    assert [row["rank"] for row in body["items"]] == [1, 1, 1]


def test_limit_and_offset_page_the_ranking(client, session_factory):
    with session_factory() as session:
        seed(session, extra_players=5)
    page = _get(client, "/ratings/players", scope="current", limit=3, offset=2)

    assert [row["rank"] for row in page["items"]] == [3, 4, 5]
    assert page["total"] == 7
    assert page["items"][0]["rating"] == 1404  # Extra P4: 1400.0 + 4


@pytest.mark.parametrize(
    "params",
    [
        {"scope": "everything"},
        {"scope": "season"},  # needs a season
        {"scope": "season", "season": "2099-00"},  # unknown
        {"scope": "season", "season": "25-26"},  # malformed
        {"scope": "current", "limit": 0},
        {"scope": "current", "limit": 101},
        {"scope": "current", "offset": -1},
        {"scope": "current", "offset": 100_001},
        {"scope": "current", "include_provisional": "maybe"},
    ],
)
def test_bad_parameters_are_422(client, ids, params):
    assert client.get("/ratings/players", params=params).status_code == 422


def test_scope_defaults_to_current(client, ids):
    assert _get(client, "/ratings/players")["scope"] == "current"


def test_no_ratings_yet_is_an_empty_list_not_an_error(client, engine):
    body = _get(client, "/ratings/players", scope="current")
    assert body == {"scope": "current", "season": None, "total": 0, "items": []}
    assert (
        client.get("/ratings/players", params={"scope": "season", "season": "2025-26"}).status_code
        == 422
    )


# --- GET /ratings/players/{id} ----------------------------------------------


def test_one_player_has_rating_rank_peak_and_a_row_per_season_newest_first(client, ids):
    body = _get(client, f"/ratings/players/{ids['star']}")

    assert body["player_id"] == ids["star"]
    assert body["name"] == "Star One"
    assert (body["rating"], body["provisional"], body["rank"]) == (1750, False, 1)
    assert (body["peak"], body["peak_season"]) == (1791, "2024-25")
    assert body["seconds"] == 90_000
    assert body["seasons"] == [
        {
            "season": "2025-26",
            "team_id": ids["A"],
            "team_abbreviation": "OKC",
            "end_rating": 1750,
            "peak_rating": 1760,
            "seconds": 2800,
            "provisional": False,
        },
        {
            "season": "2024-25",
            "team_id": ids["A"],
            "team_abbreviation": "OKC",
            "end_rating": 1770,
            "peak_rating": 1791,
            "seconds": 3000,
            "provisional": False,
        },
    ]


def test_a_provisional_or_retired_player_has_no_rank(client, ids):
    assert _get(client, f"/ratings/players/{ids['rookie']}")["rank"] is None
    retired = _get(client, f"/ratings/players/{ids['retired']}")
    assert retired["rank"] is None
    assert retired["seasons"][0]["team_abbreviation"] == "SEA"


def test_a_player_with_no_rated_game_has_a_null_rating_not_404(client, ids):
    body = _get(client, f"/ratings/players/{ids['unrated']}")

    assert body["name"] == "Nobody Six"
    assert body["rating"] is None and body["rank"] is None and body["peak"] is None
    assert body["seasons"] == []


def test_a_burn_in_only_player_has_a_rating_but_no_peak(client, ids):
    body = _get(client, f"/ratings/players/{ids['burn']}")
    assert body["rating"] == 1490
    assert body["peak"] is None and body["peak_season"] is None


def test_an_unknown_player_is_404_and_a_bad_id_is_422(client, ids):
    assert client.get("/ratings/players/999999").status_code == 404
    assert client.get("/ratings/players/abc").status_code == 422
    assert client.get("/ratings/players/0").status_code == 422
    assert client.get(f"/ratings/players/{2**63}").status_code == 422


# --- GET /ratings/teams -----------------------------------------------------


def test_teams_default_to_the_current_season_with_era_names_ranked(client, ids):
    body = _get(client, "/ratings/teams")

    assert body["season"] == "2025-26"
    assert body["items"] == [
        {
            "rank": 1,
            "team_id": ids["A"],
            "name": "Oklahoma City Thunder",
            "abbreviation": "OKC",
            "rating": 1560,
            "games": 82,
        },
        {
            "rank": 2,
            "team_id": ids["B"],
            "name": "Boston Celtics",
            "abbreviation": "BOS",
            "rating": 1481,
            "games": 82,
        },
    ]


def test_an_old_season_names_the_team_as_it_was(client, ids):
    body = _get(client, "/ratings/teams", season="1985-86")
    assert [(t["name"], t["abbreviation"]) for t in body["items"]] == [
        ("Seattle SuperSonics", "SEA")
    ]


def test_teams_with_an_unknown_or_malformed_season_is_422(client, ids):
    assert client.get("/ratings/teams", params={"season": "2099-00"}).status_code == 422
    assert client.get("/ratings/teams", params={"season": "bad"}).status_code == 422


def test_teams_with_nothing_rated_is_empty(client, engine):
    assert _get(client, "/ratings/teams") == {"season": None, "items": []}


# --- GET /ratings/method ----------------------------------------------------


def test_the_method_while_unfitted_says_so_and_shows_the_starting_values(client, monkeypatch):
    monkeypatch.setattr(params_module, "FITTED", False)
    monkeypatch.setattr(params_module, "DEFAULT_PARAMS", STARTING_PARAMS)
    body = _get(client, "/ratings/method")

    assert body["fitted"] is False
    assert body["fit"] is None and body["scores"] is None
    assert body["params"]["weights"] == dict(STARTING_PARAMS.weights)
    assert "plus-minus" in " ".join(body["inputs"]).lower()  # named as a fitting target only
    assert body["version"] == 1


def test_the_method_publishes_the_fitted_constants_windows_and_scores(client, monkeypatch):
    constants = types.ModuleType("app.ratings.constants")
    constants.FITTED = True
    constants.FIT_WINDOW = ("1981-82", "2004-05")
    constants.VALIDATION_WINDOW = ("2000-01", "2004-05")
    constants.REPORT_WINDOW = ("2005-06", "2025-26")
    constants.DATASET_DOWNLOADED = "2026-12-19"
    constants.FITTED_ON = "2026-12-21"
    constants.PM_WEIGHT = 0.01
    constants.OBJECTIVE = {"log_loss": 0.6, "pm_error": 0.9, "ridge": 0.0, "total": 0.609}
    constants.PARAMS = {
        **{k: getattr(STARTING_PARAMS, k) for k in ("k", "home_edge")},
        "weights": {"pts": 0.3},
    }
    constants.REPORT_SCORES = {
        "games": 25_000,
        "lineup": {"log_loss": 0.59, "brier": 0.2, "accuracy": 0.68},
        "elo_mov_1": {"log_loss": 0.6, "brier": 0.205, "accuracy": 0.67},
        "delta_brier": -0.005,
        "ci_low": -0.007,
        "ci_high": -0.003,
    }
    monkeypatch.setitem(sys.modules, "app.ratings.constants", constants)
    monkeypatch.setattr(params_module, "FITTED", True)
    monkeypatch.setattr(
        params_module,
        "DEFAULT_PARAMS",
        __import__("dataclasses").replace(STARTING_PARAMS, weights={"pts": 0.3}, k=0.25),
    )
    body = _get(client, "/ratings/method")

    assert body["fitted"] is True
    assert body["fit"] == {
        "fit_window": ["1981-82", "2004-05"],
        "validation_window": ["2000-01", "2004-05"],
        "report_window": ["2005-06", "2025-26"],
        "fitted_on": "2026-12-21",
        "dataset_downloaded": "2026-12-19",
        "plus_minus_weight": 0.01,
    }
    assert body["params"]["weights"] == {"pts": 0.3}
    assert body["params"]["k"] == 0.25
    assert body["scores"]["delta_brier"] == -0.005
    assert body["scores"]["lineup"]["brier"] == 0.2


def test_the_method_publishes_every_field_of_the_params(client):
    published = _get(client, "/ratings/method")["params"]

    assert set(published) == {f.name for f in dataclasses.fields(STARTING_PARAMS)}


# --- every route ------------------------------------------------------------


@pytest.mark.parametrize(
    "path",
    [
        "/ratings/players",
        "/ratings/players?scope=all-time",
        "/ratings/players/{star}",
        "/ratings/teams",
        "/ratings/method",
    ],
)
def test_every_route_is_public_and_cacheable_for_five_minutes(client, ids, path):
    response = client.get(path.format(star=ids["star"]))

    assert response.status_code == 200
    assert response.headers["cache-control"] == "public, max-age=300"


def _statements(engine, client, path: str) -> int:
    statements: list[str] = []

    def record(conn, cursor, statement, *rest):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        assert client.get(path).status_code == 200
    finally:
        event.remove(engine, "before_cursor_execute", record)
    return len(statements)


@pytest.mark.parametrize(
    "path",
    [
        "/ratings/players?scope=current",
        "/ratings/players?scope=season&season=2025-26",
        "/ratings/players?scope=all-time",
        "/ratings/players/{star}",
        "/ratings/teams",
    ],
)
def test_the_statement_count_does_not_grow_with_the_data(engine, session_factory, client, path):
    with session_factory() as session:
        ids = seed(session)
    small = _statements(engine, client, path.format(star=ids["star"]))
    with session_factory() as session:
        from app.ratings.models import PlayerRating, PlayerSeasonRating

        for n in range(40):
            from tests.events.players_support import add_player

            player = add_player(session, "Bulk", str(n))
            session.add(
                PlayerRating(
                    player_id=player.id, rating=1300 + n, provisional=False, seconds_seen=60_000,
                    last_nba_game_id=2, last_season="2025-26", peak_rating=1350 + n,
                    peak_season="2025-26",
                )
            )  # fmt: skip
            session.add(
                PlayerSeasonRating(
                    player_id=player.id, season="2025-26", team_id=ids["B"], end_rating=1300 + n,
                    peak_rating=1350 + n, seconds=2000, provisional=False,
                )
            )  # fmt: skip
        session.commit()
    assert _statements(engine, client, path.format(star=ids["star"])) == small
    assert small <= 6


def test_ratings_never_imports_events_models():
    for source in RATINGS_APP_DIR.glob("*.py"):
        text = source.read_text(encoding="utf-8")
        assert "app.events.models" not in text, source.name
        assert "from app.events import models" not in text, source.name
