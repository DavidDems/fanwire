"""The data migration that corrects two stored finals that read as ties.

No NBA game ends tied, yet two Kaggle-loaded games were stored with the away
score equal to the home score. elo-mov-1's replay refuses a scored tie (by
design, PREDICTIONS-007), so production's first forecast run failed on
2026-12-03. Both games' stored quarter line scores and box-score totals agree
with each other and give the real away score:

- 20400090 (2004-11-13, Toronto at Portland): stored 105-105; quarters
  23+22+20+37 = 102 for Toronto, so Portland 105, Toronto 102.
- 21000028 (2010-10-29, Memphis at Dallas): stored 90-90; quarters
  24+17+28+22 = 91 for Memphis, so Dallas 90, Memphis 91.

upgrade() sets each away score only while the row still holds the tied
value, so a row someone already corrected, or any other game, is untouched.
downgrade() writes nothing: it never restores a score known to be wrong.

The revision is found by its source text (the one revision that names both
game ids). Each test starts from an empty public schema.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from alembic import command
from app.db import make_engine

_BACKEND_DIR = Path(__file__).resolve().parents[1]
_PORTLAND_TORONTO = 20400090
_DALLAS_MEMPHIS = 21000028
_OTHER = 20400091


def _config() -> Config:
    return Config(str(_BACKEND_DIR / "alembic.ini"))


def _revision():
    script = ScriptDirectory.from_config(_config())
    found = [
        rev
        for rev in script.walk_revisions()
        if str(_PORTLAND_TORONTO) in Path(rev.path).read_text(encoding="utf8")
        and str(_DALLAS_MEMPHIS) in Path(rev.path).read_text(encoding="utf8")
    ]
    assert len(found) == 1, (
        "expected exactly one Alembic revision naming games 20400090 and 21000028, "
        f"found {[rev.revision for rev in found]}"
    )
    return found[0]


def _parent() -> str:
    parent = _revision().down_revision
    assert isinstance(parent, str), parent
    return parent


@pytest.fixture()
def alembic_config(postgres_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    engine = make_engine(postgres_url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    return _config()


@pytest.fixture()
def engine(postgres_url):
    engine = make_engine(postgres_url)
    yield engine
    engine.dispose()


def _seed(engine, scores: dict[int, tuple[int, int]]) -> None:
    """Two teams and one game per entry, as (home_score, away_score)."""
    with engine.begin() as conn:
        home, away = (
            conn.execute(
                text(
                    "INSERT INTO teams (nba_team_id, name, abbreviation, conference, division) "
                    "VALUES (:n, :name, :abbr, 'West', 'Northwest') RETURNING id"
                ),
                {"n": n, "name": name, "abbr": abbr},
            ).scalar_one()
            for n, name, abbr in (
                (1610612757, "Portland Trail Blazers", "POR"),
                (1610612761, "Toronto Raptors", "TOR"),
            )
        )
        for nba_game_id, (home_score, away_score) in scores.items():
            conn.execute(
                text(
                    "INSERT INTO games (nba_game_id, home_team_id, away_team_id, date, season, "
                    "home_score, away_score) VALUES (:g, :h, :a, :d, :s, :hs, :as_)"
                ),
                {
                    "g": nba_game_id,
                    "h": home,
                    "a": away,
                    "d": datetime(2004, 11, 13, 22, 0),
                    "s": "2004-05",
                    "hs": home_score,
                    "as_": away_score,
                },
            )


def _scores(engine) -> dict[int, tuple[int, int]]:
    with engine.connect() as conn:
        return {
            row.nba_game_id: (row.home_score, row.away_score)
            for row in conn.execute(text("SELECT nba_game_id, home_score, away_score FROM games"))
        }


def test_the_history_has_a_single_head():
    assert len(ScriptDirectory.from_config(_config()).get_heads()) == 1


def test_upgrade_corrects_both_tied_finals_and_nothing_else(alembic_config, engine):
    command.upgrade(alembic_config, _parent())
    _seed(
        engine,
        {_PORTLAND_TORONTO: (105, 105), _DALLAS_MEMPHIS: (90, 90), _OTHER: (100, 100)},
    )

    command.upgrade(alembic_config, _revision().revision)

    assert _scores(engine) == {
        _PORTLAND_TORONTO: (105, 102),
        _DALLAS_MEMPHIS: (90, 91),
        _OTHER: (100, 100),
    }


def test_upgrade_leaves_a_row_that_no_longer_holds_the_tie(alembic_config, engine):
    command.upgrade(alembic_config, _parent())
    _seed(engine, {_PORTLAND_TORONTO: (105, 99), _DALLAS_MEMPHIS: (88, 90)})

    command.upgrade(alembic_config, _revision().revision)

    assert _scores(engine) == {_PORTLAND_TORONTO: (105, 99), _DALLAS_MEMPHIS: (88, 90)}


def test_upgrade_without_the_games_writes_nothing(alembic_config, engine):
    command.upgrade(alembic_config, "head")

    assert _scores(engine) == {}


def test_downgrade_never_restores_a_wrong_score(alembic_config, engine):
    command.upgrade(alembic_config, _parent())
    _seed(engine, {_PORTLAND_TORONTO: (105, 105), _DALLAS_MEMPHIS: (90, 90)})
    command.upgrade(alembic_config, _revision().revision)

    command.downgrade(alembic_config, _parent())

    assert _scores(engine) == {_PORTLAND_TORONTO: (105, 102), _DALLAS_MEMPHIS: (90, 91)}
    command.upgrade(alembic_config, "head")
    assert _scores(engine) == {_PORTLAND_TORONTO: (105, 102), _DALLAS_MEMPHIS: (90, 91)}
