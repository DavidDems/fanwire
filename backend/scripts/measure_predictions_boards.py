"""Seeds a season of picks and times the leaderboards (PREDICTIONS-005).

ADR 0038 computes the boards on read and keeps a materialized table waiting
for a measured slow query; this script takes that measurement. It seeds, in
a handful of bulk `INSERT ... SELECT ... generate_series` statements in one
transaction:

- 30 synthetic teams, one non-featured model version and a final
  prediction for each of 1,230 synthetic games of one season (no games
  rows: the boards read picks and the ledger only);
- `--users` users (default 10,000), `predperf-user-1` .. `-<n>`, 90 percent
  with a verified email (every tenth is not), each following the next 50
  (fewer when there are not that many others);
- `--picks` settled picks per user (default 100), spread over the season,
  each on its own game, with the model's probability for the picked side
  and its points from SCORING_RULE, and an award ledger row per won pick.

Then it ANALYZEs and times 50 warm in-process calls of
app.predictions.boards.leaderboard for each of points/month/global,
points/season/global, beat_model/season/global and points/month/following,
as `predperf-user-1`, and prints p50 and p95 per board in milliseconds.

Reserved id range, clear of seed_perf.py's 9,000,000,000-9,199,999,999 and
the scale generator's 9,200,000,000+:
    nba_team_id = 9_500_000_000 + n
    nba_game_id = 9_510_000_000 + n
and users whose cognito_sub is `predperf-user-<n>`.

Idempotent: if `predperf-user-1` exists the seed is skipped (the timing
still runs), so a second run adds no rows.

Fail-closed: refuses to run unless `ENVIRONMENT` is exactly `"development"`
or `"perf"`, so it can never be pointed at a deployed database.

Usage (cwd backend/, DATABASE_URL at a migrated database):
    python scripts/measure_predictions_boards.py [--users N] [--picks N]
"""

from __future__ import annotations

import sys
from pathlib import Path

# scripts/ has no __init__.py: BACKEND_ROOT goes on sys.path the way
# seed_perf.py and export_openapi.py put it there.
BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

import argparse
import os
import statistics
import time
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy import Connection, Engine, text

from app.db import make_engine, make_session_factory
from app.dependencies import get_settings
from app.predictions import boards
from app.predictions.boards import Board, Period, Scope
from app.predictions.scoring import SCORING_RULE

ALLOWED_ENVIRONMENTS = ("development", "perf")
SUB_PREFIX = "predperf-user-"
MARKER_SUB = f"{SUB_PREFIX}1"
MODEL_KEY = "predperf-model"

TEAM_ID_BASE = 9_500_000_000
GAME_ID_BASE = 9_510_000_000
TEAMS = 30
GAMES = 1_230
SEASON = "2026-27"
SEASON_START = date(2026, 10, 20)
SEASON_DAYS = 175
FOLLOWS_PER_USER = 50
CALLS = 50
WARMUP_CALLS = 3
MONTH = "2027-01"

#: (label, board, period, key, scope) of each board timed.
BOARDS: tuple[tuple[str, Board, Period, str, Scope], ...] = (
    ("points/month/global", "points", "month", MONTH, "global"),
    ("points/season/global", "points", "season", SEASON, "global"),
    ("beat_model/season/global", "beat_model", "season", SEASON, "global"),
    ("points/month/following", "points", "month", MONTH, "following"),
)

_STATEMENTS: tuple[tuple[str, str], ...] = (
    (
        "teams",
        """
        INSERT INTO teams (nba_team_id, name, abbreviation, conference, division)
        SELECT :team_base + n, 'Predperf Team ' || n, 'Q' || lpad(n::text, 2, '0'),
               CASE WHEN n <= :teams / 2 THEN 'East' ELSE 'West' END, 'Predperf'
        FROM generate_series(1, :teams) AS n
        """,
    ),
    (
        "model",
        """
        INSERT INTO prediction_models (key, name, description, code_ref, status)
        VALUES (:model_key, 'Predperf model', 'Synthetic model for the boards measurement',
                'predperf', 'retired')
        """,
    ),
    (
        "pp_games",
        """
        CREATE TEMP TABLE pp_games ON COMMIT DROP AS
        SELECT g.rn, :game_base + g.rn AS nba_game_id, g.game_date,
               home.id AS home_team_id, away.id AS away_team_id,
               g.home_prob, g.points_home, g.points_away, NULL::bigint AS prediction_id
        FROM unnest(CAST(:rns AS int[]), CAST(:dates AS date[]),
                    CAST(:home_probs AS numeric(5,4)[]),
                    CAST(:points_home AS int[]), CAST(:points_away AS int[]))
             AS g(rn, game_date, home_prob, points_home, points_away)
        JOIN teams AS home ON home.nba_team_id = :team_base + g.rn % :teams + 1
        JOIN teams AS away ON away.nba_team_id = :team_base
                                                 + (g.rn % :teams + 1 + g.rn / :teams % (:teams - 1))
                                                 % :teams + 1
        """,
    ),
    (
        "predictions",
        """
        INSERT INTO model_predictions (model_id, nba_game_id, season, home_team_id,
                                       away_team_id, tipoff_at, home_win_prob,
                                       expected_margin, status, home_won)
        SELECT m.id, g.nba_game_id, :season, g.home_team_id, g.away_team_id,
               (g.game_date + time '19:30') AT TIME ZONE 'America/New_York',
               g.home_prob, 0, 'final', g.rn % 3 <> 0
        FROM pp_games AS g CROSS JOIN prediction_models AS m
        WHERE m.key = :model_key
        """,
    ),
    (
        "prediction ids",
        """
        UPDATE pp_games AS g SET prediction_id = p.id
        FROM model_predictions AS p JOIN prediction_models AS m ON m.id = p.model_id
        WHERE m.key = :model_key AND p.nba_game_id = g.nba_game_id
        """,
    ),
    (
        "users",
        """
        INSERT INTO users (cognito_sub, username, date_of_birth, email_verified)
        SELECT :sub_prefix || n, 'predperf' || n, date '1990-01-01' + n % 3650, n % 10 <> 0
        FROM generate_series(1, :users) AS n
        """,
    ),
    (
        "pp_users",
        """
        CREATE TEMP TABLE pp_users ON COMMIT DROP AS
        SELECT substring(cognito_sub FROM length(:sub_prefix) + 1)::int AS rn, id FROM users
        WHERE cognito_sub LIKE :sub_prefix || '%'
        """,
    ),
    (
        "follows",
        """
        INSERT INTO follows (follower_user_id, followed_user_id)
        SELECT follower.id, followed.id
        FROM pp_users AS follower
        CROSS JOIN generate_series(1, LEAST(:follows_per_user, :users - 1)) AS k
        JOIN pp_users AS followed ON followed.rn = (follower.rn - 1 + k) % :users + 1
        """,
    ),
    (
        "picks",
        """
        INSERT INTO picks (user_id, nba_game_id, season, game_date, picked_side,
                           picked_team_id, model_prediction_id, model_prob,
                           points_if_correct, status, created_at, updated_at, settled_at)
        SELECT u.id, g.nba_game_id, :season, g.game_date, s.side,
               CASE WHEN s.side = 'home' THEN g.home_team_id ELSE g.away_team_id END,
               g.prediction_id,
               CASE WHEN s.side = 'home' THEN g.home_prob ELSE 1 - g.home_prob END,
               CASE WHEN s.side = 'home' THEN g.points_home ELSE g.points_away END,
               CASE WHEN (u.rn * 7919 + k * 104729) % 100 < 40 + u.rn % 25
                    THEN 'won' ELSE 'lost' END,
               g.game_date - 1, g.game_date - 1, g.game_date + 1
        FROM pp_users AS u
        CROSS JOIN generate_series(0, :picks - 1) AS k
        CROSS JOIN LATERAL (
            SELECT CASE WHEN (u.rn + k) % 2 = 0 THEN 'home' ELSE 'away' END AS side
        ) AS s
        JOIN pp_games AS g ON g.rn = (u.rn * 37 + k * :step) % :games + 1
        """,
    ),
    (
        "ledger",
        """
        INSERT INTO points_ledger (user_id, pick_id, delta, kind, season, game_date, created_at)
        SELECT p.user_id, p.id, p.points_if_correct, 'award', p.season, p.game_date,
               p.settled_at
        FROM picks AS p JOIN pp_users AS u ON u.id = p.user_id
        WHERE p.status = 'won'
        """,
    ),
)


def _games() -> dict[str, list[int] | list[date] | list[Decimal]]:
    """The season's games, spread evenly over SEASON_DAYS, each with the
    model's home probability (0.20..0.80) and the points of either side."""
    rns = list(range(GAMES))
    probs = [Decimal(20 + (rn * 37) % 61) / 100 for rn in rns]
    return {
        "rns": [rn + 1 for rn in rns],
        "dates": [SEASON_START + timedelta(days=rn * SEASON_DAYS // GAMES) for rn in rns],
        "home_probs": probs,
        "points_home": [SCORING_RULE.points_if_correct(p) for p in probs],
        "points_away": [SCORING_RULE.points_if_correct(1 - p) for p in probs],
    }


def _seed(conn: Connection, users: int, picks: int) -> None:
    params = {
        "team_base": TEAM_ID_BASE,
        "game_base": GAME_ID_BASE,
        "teams": TEAMS,
        "games": GAMES,
        "season": SEASON,
        "model_key": MODEL_KEY,
        "sub_prefix": SUB_PREFIX,
        "users": users,
        "picks": picks,
        # Each user's picks land on distinct games: k * step < GAMES.
        "step": GAMES // picks,
        "follows_per_user": FOLLOWS_PER_USER,
        **_games(),
    }
    for name, sql in _STATEMENTS:
        # Each statement only binds the parameters it names.
        bound = {key: value for key, value in params.items() if f":{key}" in sql}
        started = time.perf_counter()
        result = conn.execute(text(sql), bound)
        rows = f"{result.rowcount} rows" if result.rowcount >= 0 else "done"
        print(f"  {name}: {rows} in {time.perf_counter() - started:.1f}s")


def _percentiles(samples: list[float]) -> tuple[float, float]:
    """p50 and p95 (inclusive interpolation), in milliseconds."""
    cuts = statistics.quantiles(samples, n=20, method="inclusive")
    return statistics.median(samples) * 1000, cuts[18] * 1000


def _measure(engine: Engine) -> None:
    factory = make_session_factory(engine)
    with factory() as session:
        viewer_id = session.execute(
            text("SELECT id FROM users WHERE cognito_sub = :sub"), {"sub": MARKER_SUB}
        ).scalar_one()
    for label, board, period, key, scope in BOARDS:
        samples = []
        for call in range(WARMUP_CALLS + CALLS):
            with factory() as session:
                started = time.perf_counter()
                boards.leaderboard(
                    session,
                    board=board,
                    period=period,
                    key=key,
                    scope=scope,
                    before_rank=None,
                    viewer_id=viewer_id,
                )
                elapsed = time.perf_counter() - started
            if call >= WARMUP_CALLS:
                samples.append(elapsed)
        p50, p95 = _percentiles(samples)
        print(f"{label}: p50 {p50:.1f} ms, p95 {p95:.1f} ms ({CALLS} warm calls)")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--users", type=int, default=10_000)
    parser.add_argument("--picks", type=int, default=100)
    args = parser.parse_args()
    if args.users < 2 or not 1 <= args.picks <= GAMES:
        parser.error(f"--users must be at least 2 and --picks between 1 and {GAMES}")

    environment = os.environ.get("ENVIRONMENT")
    if environment not in ALLOWED_ENVIRONMENTS:
        print(
            f"refusing to run: ENVIRONMENT={environment!r}, but this script only ever "
            f"runs in one of {ALLOWED_ENVIRONMENTS!r} -- it writes synthetic users and "
            "picks that must never reach a real database",
            file=sys.stderr,
        )
        return 1

    engine = make_engine(get_settings().database_url)
    try:
        with engine.begin() as conn:
            seeded = conn.execute(
                text("SELECT 1 FROM users WHERE cognito_sub = :sub"), {"sub": MARKER_SUB}
            ).first()
            if seeded:
                print(f"already seeded ({MARKER_SUB} exists); timing only")
            else:
                started = time.perf_counter()
                _seed(conn, args.users, args.picks)
                print(f"seeded in {time.perf_counter() - started:.1f}s")
        with engine.begin() as conn:
            conn.execute(text("ANALYZE users, follows, picks, points_ledger"))
        _measure(engine)
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
