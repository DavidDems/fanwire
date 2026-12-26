"""backend/scripts/ratings_fit.py end to end (RATINGS-002), in process.

DATABASE_URL points at a testcontainers database holding six small seasons of
box scores. The script reads through `app.events.service.rating_games`, fits,
writes constants.py and prints the report. It writes nothing to the database.
"""

from __future__ import annotations

import dataclasses
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import text

from app.db import Base, make_engine, make_session_factory
from app.dependencies import get_settings
from app.events.models import Game, Player, PlayerGameStats, Team
from app.ratings.params import DEFAULT_PARAMS, RatingParams
from app.ratings.replay import replay
from tests.clear_tables import clear_tables

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts import ratings_fit

SEASONS = ["1981-82", "1982-83", "1983-84", "1984-85", "1985-86", "1986-87"]
HEADINGS = [
    "## Fitted constants",
    "## Lineup forecast against elo-mov-1",
    "## Team-model terms",
    "## Era check",
    "## Spot-check list",
]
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
def seeded(postgres_url, monkeypatch):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    rng = random.Random(8)
    with make_session_factory(engine)() as session:
        teams = []
        for n in range(4):
            team = Team(
                nba_team_id=n + 1,
                name=f"T{n}",
                abbreviation=f"T{n}",
                conference="East",
                division="A",
            )
            session.add(team)
            teams.append(team)
        session.flush()
        players = []
        for n, team in enumerate(teams):
            for slot in range(6):
                player = Player(
                    nba_person_id=n * 10 + slot + 1, first_name=f"P{n}{slot}", last_name="X"
                )
                session.add(player)
                players.append((team, player))
        session.flush()
        number = 0
        for s, season in enumerate(SEASONS):
            for g in range(24):
                number += 1
                home, away = rng.sample(teams, 2)
                game = Game(
                    nba_game_id=number,
                    home_team_id=home.id,
                    away_team_id=away.id,
                    date=datetime(1981 + s, 11, 1) + timedelta(days=g),
                    season=season,
                    home_score=100 + rng.choice([-9, -5, -2, 1, 3, 6, 11]),
                    away_score=100,
                    game_type="regular",
                )
                session.add(game)
                session.flush()
                for team, player in players:
                    if team.id not in (home.id, away.id):
                        continue
                    values = dict.fromkeys(STATS, 0)
                    values.update(
                        field_goals_attempted=rng.randint(3, 15), points=rng.randint(0, 25)
                    )
                    session.add(
                        PlayerGameStats(
                            game_id=game.id,
                            team_id=team.id,
                            player_id=player.id,
                            starter=False,
                            seconds_played=rng.randint(900, 2400),
                            plus_minus=None,
                            **values,
                        )
                    )
        session.commit()
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    get_settings.cache_clear()
    yield engine
    get_settings.cache_clear()
    clear_tables(engine)
    engine.dispose()


def _main(argv: list[str]):
    try:
        return ratings_fit.main(argv)
    except SystemExit as exc:
        return exc.code


def _argv(out: Path, *extra: str) -> list[str]:
    return [
        "--data-from-db",
        "--out",
        str(out),
        "--from-season",
        "1981-82",
        "--fit-from",
        "1981-82",
        "--fit-to",
        "1984-85",
        "--validation-from",
        "1984-85",
        "--report-from",
        "1985-86",
        "--report-to",
        "1986-87",
        "--sweeps",
        "1",
        "--parameters",
        "k,home_edge",
        "--pm-weights",
        "0",
        "--downloaded",
        "2026-12-19",
        *extra,
    ]


def test_the_script_writes_constants_that_parse_and_replay_and_prints_the_report(
    seeded, tmp_path, capsys
):
    out = tmp_path / "constants.py"
    assert _main(_argv(out)) in (0, None)

    source = out.read_text(encoding="utf-8")
    namespace: dict = {}
    exec(compile(source, str(out), "exec"), namespace)  # noqa: S102 -- the script's own output
    assert namespace["FITTED"] is True
    assert namespace["DATASET_DOWNLOADED"] == "2026-12-19"
    params = RatingParams(**namespace["PARAMS"])
    from app.events.service import rating_games

    with make_session_factory(seeded)() as session:
        games = rating_games(session, "1981-82")
    assert replay(games, params).teams

    printed = capsys.readouterr().out
    positions = [printed.find(heading) for heading in HEADINGS]
    assert all(p >= 0 for p in positions), printed
    assert positions == sorted(positions)
    assert "1985-86" in printed  # the spot-check list names seasons


def test_the_script_writes_the_report_file_when_asked_and_nothing_to_the_database(seeded, tmp_path):
    report = tmp_path / "report.md"
    assert _main(_argv(tmp_path / "constants.py", "--report-out", str(report))) in (0, None)
    assert report.read_text(encoding="utf-8").startswith("---\ntype: reference\n---")
    with seeded.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM games")).scalar_one() == 24 * len(SEASONS)


def test_the_spot_check_lists_are_written_beside_the_report_as_their_own_doc(seeded, tmp_path):
    report = tmp_path / "0x0Ab-ratings-fit-results.md"
    assert _main(_argv(tmp_path / "constants.py", "--report-out", str(report))) in (0, None)

    spot = (tmp_path / "0x0Ac-ratings-spot-check.md").read_text(encoding="utf-8")
    results = report.read_text(encoding="utf-8")
    assert spot.startswith("---\ntype: reference\n---")
    assert "### Top 50 by all-time peak" in spot
    assert "### Top 50 by all-time peak" not in results
    assert "[[0x0Ac-ratings-spot-check]]" in results


def _written_params(out: Path) -> RatingParams:
    namespace: dict = {}
    exec(compile(out.read_text(encoding="utf-8"), str(out), "exec"), namespace)  # noqa: S102 -- the script's own output
    return RatingParams(**namespace["PARAMS"])


def test_a_rule_chosen_by_an_experiment_is_scored_and_written_without_a_search(seeded, tmp_path):
    out = tmp_path / "constants.py"
    rule = ["--set", "deviation_scale=3", "--set", "anchor=0.9", "--set", "uncertainty_h=15000"]

    assert _main(_argv(out, "--parameters", "none", *rule)) in (0, None)

    assert _written_params(out) == dataclasses.replace(
        DEFAULT_PARAMS, deviation_scale=3.0, anchor=0.9, uncertainty_h=15000.0
    )


def test_the_validation_window_can_end_after_the_fit_and_the_report_lists_the_rule(
    seeded, tmp_path, capsys
):
    out = tmp_path / "constants.py"
    windows = ["--validation-from", "1985-86", "--validation-to", "1985-86"]
    rule = ["--report-from", "1986-87", "--parameters", "none", "--set", "deviation_scale=3"]

    assert _main(_argv(out, *windows, *rule)) in (0, None)

    source = out.read_text(encoding="utf-8")
    assert "VALIDATION_WINDOW = ('1985-86', '1985-86')" in source
    assert "REPORT_WINDOW = ('1986-87', '1986-87')" in source
    assert "| deviation scale | 3 |" in capsys.readouterr().out


def test_setting_a_name_that_is_not_a_parameter_is_refused(tmp_path, capsys):
    assert _main(_argv(tmp_path / "constants.py", "--set", "deviaton_scale=3")) == 2
    assert "deviaton_scale" in capsys.readouterr().err


def test_a_database_it_cannot_read_exits_1_without_printing_the_url(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("DATABASE_URL", "postgresql+nosuchdriver://nobody:secret@127.0.0.1:1/none")
    get_settings.cache_clear()
    try:
        assert _main(_argv(tmp_path / "constants.py")) == 1
    finally:
        get_settings.cache_clear()
    err = capsys.readouterr().err
    assert "secret" not in err
