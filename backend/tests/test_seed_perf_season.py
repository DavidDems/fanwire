"""PERF-006: backend/scripts/seed_perf.py's current season, per AGENTS.md TDD
workflow. Written before the script writes one.

On top of PERF-001's rows (tests/test_seed_perf.py), the seed adds 60 finished
games of the last 30 days and 40 scheduled games of the next 7, all labelled
with app.events.dataset.current_season of today, and for each of the 300 users
settled picks on at least 20 finished games and an open pick on 5 scheduled
ones, so the schedule, rankings and pick journeys have real rows.

How the state is shared: one migrated database and one seeded one per module,
each made once. Nothing writes to the seeded one: a test that runs a script
works on a copy (CREATE DATABASE ... TEMPLATE), and the routes and the
settlement run inside a transaction that is rolled back.

Time: every expectation is measured from the database's now(), read just
before and just after the seed ran, and compared as instants, so no result
depends on the hour, the month or the season the suite runs in. Stored game
dates are naive US Eastern (app.events.service.eastern_instant).
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest
import sqlalchemy
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from alembic import command
from app.db import make_engine
from app.dependencies import get_session, get_settings
from app.events.dataset import current_season
from app.events.service import EASTERN, eastern_instant
from app.main import app
from app.predictions import settlement
from app.predictions.scoring import SCORING_RULE
from app.users.auth import FakeTokenVerifier, VerifiedIdentity
from app.users.dependencies import get_token_verifier

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_SEED = "seed_perf.py"
_SCALE = "generate_scale_fixture.py"
#: generate_scale_fixture.py's smallest accepted arguments.
_SCALE_ARGS = ("--seasons", "1", "--games-per-team", "4")

_GAME_BASE = 9_100_000_000
_OLD_GAMES = 600
_RESERVED_END = 9_200_000_000  # generate_scale_fixture.py's ids start here

_USERS = 300
_POSTS = 20_500
_FINISHED = 60
_SCHEDULED = 40
_MIN_SETTLED = 20
_OPEN = 5
_MIN_UNPICKED = 10
_SEED_TIME_LIMIT_SECONDS = 20

_CALLER = "perf-user-1"


# --- databases and scripts ----------------------------------------------


@contextmanager
def _database(server, name: str, template: str | None = None) -> Iterator[str]:
    """An empty database, or a copy of `template`, dropped at the end. A
    template must have no open connection."""
    admin_url = server.get_connection_url().replace("psycopg2", "psycopg")
    admin = sqlalchemy.create_engine(admin_url, isolation_level="AUTOCOMMIT")
    source = "" if template is None else f' TEMPLATE "{template}"'
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
        conn.execute(text(f'CREATE DATABASE "{name}"{source}'))
    try:
        yield admin_url.rsplit("/", 1)[0] + "/" + name
    finally:
        with admin.connect() as conn:
            conn.execute(text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()


def _run(
    url: str, script: str, *args: str, environment: str | None = "perf"
) -> subprocess.CompletedProcess[str]:
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.pop("ENVIRONMENT", None)
    env.pop("PERF_JWKS_PATH", None)
    env["DATABASE_URL"] = url
    if environment is not None:
        env["ENVIRONMENT"] = environment
    return subprocess.run(
        [sys.executable, str(_BACKEND_DIR / "scripts" / script), *args],
        check=False,
        cwd=_BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
        timeout=600,
    )


def _rows(url: str, sql: str, **params) -> list[tuple]:
    engine = make_engine(url)
    try:
        with engine.connect() as conn:
            return [tuple(row) for row in conn.execute(text(sql), params)]
    finally:
        engine.dispose()


def _scalar(url: str, sql: str, **params):
    ((value,),) = _rows(url, sql, **params)
    return value


def _table_counts(url: str) -> dict[str, int]:
    """Every table's row count, whichever tables the seed writes."""
    tables = [
        name
        for (name,) in _rows(
            url,
            "SELECT table_name FROM information_schema.tables"
            " WHERE table_schema = 'public' AND table_type = 'BASE TABLE' ORDER BY 1",
        )
    ]
    counts = " UNION ALL ".join(f"SELECT '{t}', count(*) FROM \"{t}\"" for t in tables)
    return dict(_rows(url, counts))


@pytest.fixture(scope="module")
def migrated(_postgres_server):
    """The name of a migrated, empty database, for copying."""
    name = "t_seed_perf_season_migrated"
    with _database(_postgres_server, name) as url:
        with pytest.MonkeyPatch.context() as mp:
            mp.setenv("DATABASE_URL", url)
            mp.delenv("ENVIRONMENT", raising=False)
            mp.delenv("PERF_JWKS_PATH", raising=False)
            command.upgrade(Config(str(_BACKEND_DIR / "alembic.ini")), "head")
        yield name


@pytest.fixture(scope="module")
def seeded(_postgres_server, migrated):
    """One perf seed, read-only: its url and name, how long the script took,
    and the database clock just before and just after it."""
    name = "t_seed_perf_season_seeded"
    with _database(_postgres_server, name, template=migrated) as url:
        before = _scalar(url, "SELECT now()")
        started = time.monotonic()
        result = _run(url, _SEED)
        elapsed = time.monotonic() - started
        after = _scalar(url, "SELECT now()")
        assert result.returncode == 0, result.stderr
        yield SimpleNamespace(url=url, name=name, elapsed=elapsed, before=before, after=after)


def _season_labels(seeded) -> set[str]:
    """The app's label for the seed's day: one, or two if the seed ran across
    midnight Eastern into 1 October."""
    return {current_season(at.astimezone(EASTERN).date()) for at in (seeded.before, seeded.after)}


# --- the stored rows ----------------------------------------------------


def _finished_games(url: str) -> list[tuple]:
    """(nba_game_id, season, date, home_team_id, away_team_id, home_score,
    away_score) of the reserved-range games past the first 600."""
    return _rows(
        url,
        "SELECT nba_game_id, season, date, home_team_id, away_team_id, home_score, away_score"
        " FROM games WHERE nba_game_id > :old AND nba_game_id < :end ORDER BY nba_game_id",
        old=_GAME_BASE + _OLD_GAMES,
        end=_RESERVED_END,
    )


def _scheduled_games(url: str) -> list[tuple]:
    """(nba_game_id, season, date, home_team_id, away_team_id) of every
    schedule row not played, whatever its id."""
    return _rows(
        url,
        "SELECT nba_game_id, season, date, home_team_id, away_team_id FROM scheduled_games AS s"
        " WHERE NOT EXISTS (SELECT 1 FROM games AS g WHERE g.nba_game_id = s.nba_game_id)"
        " ORDER BY nba_game_id",
    )


def _picks_per_user(url: str) -> dict[str, tuple[int, int]]:
    """cognito_sub -> (settled picks on finished new games, open picks on
    scheduled games), a user with none included."""
    rows = _rows(
        url,
        "SELECT u.cognito_sub,"
        " count(DISTINCT g.nba_game_id) FILTER (WHERE p.status IN ('won', 'lost')),"
        " count(DISTINCT s.nba_game_id) FILTER (WHERE p.status = 'open' AND g.id IS NULL)"
        " FROM users AS u"
        " LEFT JOIN picks AS p ON p.user_id = u.id"
        " LEFT JOIN games AS g ON g.nba_game_id = p.nba_game_id AND g.nba_game_id > :old"
        " LEFT JOIN scheduled_games AS s ON s.nba_game_id = p.nba_game_id"
        " GROUP BY u.cognito_sub",
        old=_GAME_BASE + _OLD_GAMES,
    )
    return {sub: (settled, open_) for sub, settled, open_ in rows}


def _assert_picks_for_every_user(url: str) -> None:
    per_user = _picks_per_user(url)
    assert len(per_user) == _USERS
    short = {sub: found for sub, found in per_user.items() if found[0] < _MIN_SETTLED}
    assert not short, f"{len(short)} users have fewer than {_MIN_SETTLED} settled picks"
    assert {open_ for _, open_ in per_user.values()} == {_OPEN}


def test_adds_60_finished_games_in_the_last_30_days(seeded):
    games = _finished_games(seeded.url)

    assert len(games) == _FINISHED
    for nba_game_id, _, played, home, away, home_score, away_score in games:
        starts_at = eastern_instant(played)
        assert seeded.before - timedelta(days=30) <= starts_at <= seeded.after, nba_game_id
        assert home != away, nba_game_id
        # A result the app can settle: 0-0 is "no score", a tie is void.
        assert home_score > 0 and away_score > 0 and home_score != away_score, nba_game_id


def test_adds_40_scheduled_games_in_the_next_7_days(seeded):
    games = _scheduled_games(seeded.url)

    assert len(games) == _SCHEDULED
    for nba_game_id, _, tip_off, home, away in games:
        starts_at = eastern_instant(tip_off)
        assert starts_at >= seeded.before + timedelta(hours=24), nba_game_id
        assert starts_at <= seeded.after + timedelta(days=7), nba_game_id
        # A game with an undecided team takes no pick.
        assert home is not None and away is not None and home != away, nba_game_id


def test_the_new_games_have_the_apps_label_for_today(seeded):
    seasons = {game[1] for game in (*_finished_games(seeded.url), *_scheduled_games(seeded.url))}

    assert len(seasons) == 1
    assert seasons <= _season_labels(seeded)


def test_every_game_id_is_in_the_reserved_range(seeded):
    ids = [
        row[0]
        for row in _rows(
            seeded.url,
            "SELECT nba_game_id FROM games UNION ALL SELECT nba_game_id FROM scheduled_games",
        )
    ]

    # One id per game across both tables: a scheduled id that is also a stored
    # game's would read as that game's result.
    assert len(set(ids)) == len(ids) == _OLD_GAMES + _FINISHED + _SCHEDULED
    assert min(ids) > _GAME_BASE and max(ids) < _RESERVED_END


# --- the old rows stay as they were --------------------------------------

# md5 over the rows seed_perf.py wrote before PERF-006, ids included, computed
# on this suite's Postgres image from three separate seeds. The ids follow the
# order the script's INSERT ... SELECT joins return rows in: if only a Postgres
# upgrade changed that order, recompute them.
_OLD_ROWS = {
    "games": (
        600,
        "e6f62dff8839e4ec464bee5b32dd8140",
        (
            "SELECT count(*), min(id), max(id), md5(string_agg(concat_ws('|', nba_game_id,"
            " home_team_id, away_team_id, date, season, home_score, away_score, venue, game_type),"
            " ',' ORDER BY nba_game_id))"
            " FROM games WHERE nba_game_id <= 9100000600"
        ),
    ),
    "game ids": (
        600,
        "a5b626b67cbf5c164a7f3b7c2e636ea5",
        (
            "SELECT count(*), min(id), max(id),"
            " md5(string_agg(nba_game_id || '|' || id, ',' ORDER BY nba_game_id))"
            " FROM games WHERE nba_game_id <= 9100000600"
        ),
    ),
    "users": (
        300,
        "b43da1f1037e9d203c3329ef534b2949",
        (
            "SELECT count(*), min(id), max(id),"
            " md5(string_agg(concat_ws('|', cognito_sub, id, username, preferred_team_id),"
            " ',' ORDER BY id)) FROM users"
        ),
    ),
    "posts": (
        20_500,
        "0bbfdf42ff0f870699253505e5aa5d80",
        (
            "SELECT count(*), min(id), max(id), md5(string_agg(concat_ws('|', id, author_id, text,"
            " parent_post_id, original_post_id, is_reply, is_repost), ',' ORDER BY id)) FROM posts"
        ),
    ),
}


@pytest.mark.parametrize("rows", list(_OLD_ROWS))
def test_the_existing_rows_keep_their_ids_and_counts(seeded, rows):
    count, digest, sql = _OLD_ROWS[rows]

    assert _rows(seeded.url, sql) == [(count, 1, count, digest)]


# --- picks --------------------------------------------------------------


def test_every_user_has_settled_picks_on_20_games_and_5_open_picks(seeded):
    _assert_picks_for_every_user(seeded.url)


def test_ten_scheduled_games_have_no_pick_by_the_first_user(seeded):
    assert len(_unpicked_by_caller(seeded.url)) >= _MIN_UNPICKED


def _unpicked_by_caller(url: str) -> list[int]:
    picked = {
        row[0]
        for row in _rows(
            url,
            "SELECT p.nba_game_id FROM picks AS p JOIN users AS u ON u.id = p.user_id"
            " WHERE u.cognito_sub = :sub",
            sub=_CALLER,
        )
    }
    return [game[0] for game in _scheduled_games(url) if game[0] not in picked]


def test_each_pick_agrees_with_its_game(seeded):
    """The season, Eastern game day and team that a pick through the route
    would have stored, on every pick."""
    picks = _rows(
        seeded.url,
        "SELECT p.season = g.season AND p.game_date = g.date::date"
        "   AND p.picked_team_id ="
        "       CASE p.picked_side WHEN 'home' THEN g.home_team_id ELSE g.away_team_id END,"
        " count(*)"
        " FROM picks AS p LEFT JOIN ("
        "   SELECT nba_game_id, season, date, home_team_id, away_team_id FROM games"
        "   UNION ALL"
        "   SELECT nba_game_id, season, date, home_team_id, away_team_id FROM scheduled_games"
        " ) AS g USING (nba_game_id) GROUP BY 1",
    )

    assert [agrees for agrees, _ in picks] == [True]


def test_a_correct_pick_is_worth_what_the_apps_scoring_rule_gives(seeded):
    pairs = _rows(seeded.url, "SELECT DISTINCT model_prob, points_if_correct FROM picks")

    assert pairs, "no picks"
    for model_prob, points in pairs:
        assert points == SCORING_RULE.points_if_correct(model_prob), model_prob


# --- settlement, by the app's own code ------------------------------------


@pytest.fixture()
def app_settings(seeded, monkeypatch):
    """The process settings the app reads, on the seeded database with
    PREDICTIONS_ENABLED on."""
    monkeypatch.setenv("DATABASE_URL", seeded.url)
    monkeypatch.setenv("PREDICTIONS_ENABLED", "true")
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("PERF_JWKS_PATH", raising=False)
    monkeypatch.delenv("PREDICTION_VOID_AFTER_HOURS", raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def rolled_back(seeded, app_settings):
    """A connection in a transaction that is never committed."""
    engine = make_engine(seeded.url)
    try:
        with engine.connect() as conn:
            transaction = conn.begin()
            try:
                yield conn
            finally:
                transaction.rollback()
    finally:
        engine.dispose()


def _settled_state(conn) -> tuple[dict, Counter]:
    """(pick id -> status and whether settled_at is set, the ledger's rows)."""
    picks = {
        row.id: (row.status, row.settled)
        for row in conn.execute(
            text("SELECT id, status, settled_at IS NOT NULL AS settled FROM picks")
        )
    }
    ledger = Counter(
        tuple(row)
        for row in conn.execute(
            text("SELECT user_id, pick_id, delta, kind, season, game_date FROM points_ledger")
        )
    )
    return picks, ledger


def test_results_and_points_are_what_the_apps_settlement_writes(rolled_back):
    """The same picks, reopened with an empty ledger and settled by the app."""
    seeded_picks, seeded_ledger = _settled_state(rolled_back)
    statuses = Counter(status for status, _ in seeded_picks.values())
    assert statuses["won"] and statuses["lost"], f"no won and lost picks: {dict(statuses)}"

    rolled_back.execute(text("DELETE FROM points_ledger"))
    rolled_back.execute(
        text("UPDATE picks SET status = 'open', settled_at = NULL WHERE status <> 'open'")
    )
    with Session(rolled_back, join_transaction_mode="create_savepoint") as session:
        settlement.run(session)
        session.commit()
    settled_picks, settled_ledger = _settled_state(rolled_back)

    assert seeded_picks == settled_picks
    assert seeded_ledger == settled_ledger


def test_the_apps_settlement_finds_nothing_to_change(rolled_back):
    picks, _ = before = _settled_state(rolled_back)
    assert picks, "no picks"

    with Session(rolled_back, join_transaction_mode="create_savepoint") as session:
        result = settlement.run(session)
        session.commit()

    assert (result.picks_won, result.picks_lost, result.picks_voided) == (0, 0, 0)
    assert result.ledger_entries == 0
    assert _settled_state(rolled_back) == before


# --- the routes -----------------------------------------------------------


@pytest.fixture()
def client(rolled_back):
    """The real app signed in as perf-user-1, its sessions inside the
    rolled-back transaction, so a route's commit leaves the seed as it was."""
    saved = dict(app.dependency_overrides)

    def _session() -> Iterator[Session]:
        with Session(
            rolled_back,
            autoflush=False,
            expire_on_commit=False,
            join_transaction_mode="create_savepoint",
        ) as session:
            yield session

    app.dependency_overrides[get_session] = _session
    app.dependency_overrides[get_token_verifier] = lambda: FakeTokenVerifier(
        VerifiedIdentity(sub=_CALLER)
    )
    try:
        yield TestClient(app, headers={"Authorization": "Bearer perf"})
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(saved)


def _season(seeded) -> str:
    """The seeded games' season, or today's label while there are none."""
    games = _scheduled_games(seeded.url)
    return games[0][1] if games else max(_season_labels(seeded))


def test_the_season_leaderboard_ranks_at_least_50_users(seeded, client):
    response = client.get(
        "/predictions/leaderboards", params={"period": "season", "key": _season(seeded)}
    )

    assert response.status_code == 200, response.text
    entries = response.json()["entries"]
    assert len({entry["user"]["id"] for entry in entries}) >= 50
    assert all(entry["rank"] >= 1 for entry in entries)


def test_the_next_7_days_of_prediction_games_are_the_40_scheduled(seeded, client):
    def eastern_day(at: datetime, days: int = 0) -> str:
        return (at.astimezone(EASTERN).date() + timedelta(days=days)).isoformat()

    response = client.get(
        "/predictions/games",
        params={
            "season": _season(seeded),
            "date_from": eastern_day(seeded.before),
            "date_to": eastern_day(seeded.after, days=7),
        },
    )

    assert response.status_code == 200, response.text
    # Whole days: a game that finished earlier today is in the answer too.
    still_to_come = [g["nba_game_id"] for g in response.json()["games"] if g["state"] == "open"]
    assert len(still_to_come) == _SCHEDULED
    assert set(still_to_come) == {game[0] for game in _scheduled_games(seeded.url)}


def test_the_season_schedule_has_the_finished_and_the_scheduled_games(seeded, client):
    response = client.get(f"/events/seasons/{_season(seeded)}/schedule")

    assert response.status_code == 200, response.text
    games = response.json()["games"]
    assert Counter(game["status"] for game in games) == {
        "final": _FINISHED,
        "scheduled": _SCHEDULED,
    }
    for game in games:
        if game["status"] == "scheduled":
            assert game["home_score"] is None and game["away_score"] is None, game


def test_a_perf_user_can_pick_a_scheduled_game_with_no_pick(seeded, client):
    unpicked = _unpicked_by_caller(seeded.url)
    assert unpicked, f"no scheduled game without a pick by {_CALLER}"

    response = client.put(f"/predictions/picks/{unpicked[0]}", json={"side": "home"})

    assert response.is_success, response.text
    assert response.json()["nba_game_id"] == unpicked[0]
    assert response.json()["status"] == "open"


def test_the_load_tests_game_list_opens_every_new_finished_game(seeded, client):
    """perf/fanwire.js takes its game ids from this list and opens them."""
    listed = client.get("/events/games", params={"limit": 200})
    assert listed.status_code == 200, listed.text
    new_ids = {
        row[0]
        for row in _rows(
            seeded.url,
            "SELECT id FROM games WHERE nba_game_id > :old",
            old=_GAME_BASE + _OLD_GAMES,
        )
    }

    assert len(new_ids) == _FINISHED
    assert new_ids <= {game["id"] for game in listed.json()}
    for game_id in new_ids:
        assert client.get(f"/events/games/{game_id}").status_code == 200, game_id


# --- the script -----------------------------------------------------------


def test_the_whole_seed_takes_under_20_seconds(seeded):
    assert seeded.elapsed < _SEED_TIME_LIMIT_SECONDS


def test_a_second_run_adds_no_rows(_postgres_server, seeded):
    with _database(_postgres_server, "t_seed_perf_season_twice", template=seeded.name) as url:
        before = _table_counts(url)
        assert before["games"] == _OLD_GAMES + _FINISHED
        assert before["scheduled_games"] == _SCHEDULED

        result = _run(url, _SEED)

        assert result.returncode == 0, result.stderr
        assert _table_counts(url) == before


@pytest.mark.parametrize("environment", [None, "production"])
def test_refuses_elsewhere_and_writes_nothing_to_any_table(_postgres_server, migrated, environment):
    with _database(_postgres_server, "t_seed_perf_season_refusal", template=migrated) as url:
        before = _table_counts(url)

        result = _run(url, _SEED, environment=environment)

        assert result.returncode != 0
        assert "refusing to run" in result.stderr
        assert _table_counts(url) == before


# --- with generate_scale_fixture.py, in both orders -------------------------


def _assert_seeded(url: str) -> None:
    """This seed's rows, whatever the other script wrote."""
    assert _scalar(url, "SELECT count(*) FROM games WHERE nba_game_id <= 9100000600") == _OLD_GAMES
    assert len(_finished_games(url)) == _FINISHED
    assert len(_scheduled_games(url)) == _SCHEDULED
    assert _scalar(url, "SELECT count(*) FROM posts") == _POSTS
    _assert_picks_for_every_user(url)


def _generated_games(url: str) -> int:
    return _scalar(
        url, "SELECT count(*) FROM games WHERE nba_game_id >= :start", start=_RESERVED_END
    )


def test_the_scale_fixture_runs_after_this_seed(_postgres_server, seeded):
    with _database(_postgres_server, "t_seed_perf_season_scale", template=seeded.name) as url:
        result = _run(url, _SCALE, *_SCALE_ARGS)

        assert result.returncode == 0, result.stdout + result.stderr
        assert _generated_games(url) > 0
        _assert_seeded(url)


def test_this_seed_runs_after_the_scale_fixture(_postgres_server, migrated):
    with _database(_postgres_server, "t_scale_seed_perf_season", template=migrated) as url:
        generated = _run(url, _SCALE, *_SCALE_ARGS)
        assert generated.returncode == 0, generated.stdout + generated.stderr
        games = _generated_games(url)
        assert games > 0

        result = _run(url, _SEED)

        assert result.returncode == 0, result.stderr
        assert _generated_games(url) == games
        _assert_seeded(url)
