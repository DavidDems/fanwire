"""PREDICTIONS-004: backend/scripts/predictions_run.py settle.

Run in process, `main(argv) -> int`, with DATABASE_URL pointing at the test
database (the URL carries the fixed clock's search path, so the script's own
engine reads tests/predictions/db_clock.py's instant). The script builds its
session from app.dependencies.get_settings() and, in this order, does
`with settlement.locked(session):` run and commit, then publishes through
app.dependencies.get_event_bus(). It prints the result as one JSON object and
exits 0; locked, it prints 'already running' and exits 1; a failure's message
goes through app.migrate.redact; an unknown command exits 2.

The bus is replaced by patching get_event_bus where the script can look it
up (app.dependencies, and the script's own name if it imported it).
"""

from __future__ import annotations

import json
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import quote

import pytest
from sqlalchemy import Engine, text

import app.dependencies
from app.dependencies import get_settings
from app.eventbus import EventPublisher, InMemoryEventPublisher, PostEventBus
from app.predictions import settlement
from tests.predictions import db_clock, support

BACKEND_ROOT = Path(__file__).resolve().parents[2]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from scripts import predictions_run

GAME = 22600501
STARTS = datetime(2027, 1, 15, 19, 30)  # US Eastern; the lock is 00:30Z next day
LOCK = datetime(2027, 1, 16, 0, 30, tzinfo=UTC)
AFTER = LOCK + timedelta(hours=3)
# The fixed clock's search path, and support.TIMEOUT_OPTIONS so the script's
# own connections fail fast instead of hanging on a held lock.
_CLOCK_OPTIONS = "?options=" + quote(
    f"-c search_path=test_clock,pg_catalog,public {support.TIMEOUT_OPTIONS}"
)


@pytest.fixture(scope="module")
def db(postgres_url):
    db = support.create_timed_schema(postgres_url)
    yield db
    support.drop_schema(db)


class _Recording(EventPublisher):
    """Records each event with what a second connection saw at publish time."""

    def __init__(self, engine: Engine, pick_id: int) -> None:
        self.engine = engine
        self.pick_id = pick_id
        self.inner = InMemoryEventPublisher()
        self.seen: list[tuple[str, bool]] = []

    def put_event(self, *, source: str, detail_type: str, detail: str) -> None:
        with self.engine.connect() as conn:
            status = conn.execute(
                text("SELECT status FROM picks WHERE id = :id"), {"id": self.pick_id}
            ).scalar_one()
            lock_free = conn.execute(
                text("SELECT pg_try_advisory_lock(:k)"), {"k": settlement.PREDICTIONS_LOCK_KEY}
            ).scalar_one()
            if lock_free:  # taken only to probe; released at once
                conn.execute(
                    text("SELECT pg_advisory_unlock(:k)"), {"k": settlement.PREDICTIONS_LOCK_KEY}
                )
        self.seen.append((status, lock_free))
        self.inner.put_event(source=source, detail_type=detail_type, detail=detail)


@pytest.fixture()
def cli(db, postgres_url, monkeypatch):
    """An open home pick on a final the home side won; the clock at AFTER."""
    support.reset(db.engine)
    home, away = support.add_teams(db.engine)
    picker = support.add_user(db.engine, "picker")
    support.add_scheduled(db.engine, GAME, STARTS, home=home, away=away)
    support.add_result(db.engine, GAME, STARTS, home=home, away=away, home_score=110, away_score=99)
    pick = support.add_pick(
        db.engine,
        user_id=picker.id,
        nba_game_id=GAME,
        team_id=home,
        updated_at=LOCK - timedelta(days=2),
        game_date=date(2027, 1, 15),
    )
    db_clock.set_clock(db.engine, AFTER)

    url = postgres_url + _CLOCK_OPTIONS
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.delenv("PREDICTION_VOID_AFTER_HOURS", raising=False)
    get_settings.cache_clear()
    publisher = _Recording(db.engine, pick)
    bus = PostEventBus(publisher)
    monkeypatch.setattr(app.dependencies, "get_event_bus", lambda: bus)
    monkeypatch.setattr(predictions_run, "get_event_bus", lambda: bus, raising=False)
    yield SimpleNamespace(
        engine=db.engine, url=url, picker=picker, pick=pick, home=home, publisher=publisher
    )
    get_settings.cache_clear()


def _main(argv: list[str]) -> int | str | None:
    try:
        return predictions_run.main(argv)
    except SystemExit as exc:
        return exc.code


def test_settle_runs_commits_then_publishes_and_prints_the_result(cli, capsys):
    assert _main(["settle"]) in (0, None)

    out = json.loads(capsys.readouterr().out)
    assert out["picks_won"] == 1
    assert out["ledger_entries"] == 1
    assert out["users"] == [
        {
            "user_id": cli.picker.id,
            "season": "2026-27",
            "game_day": "2027-01-15",
            "won": 1,
            "lost": 0,
            "voided": 0,
            "points": 10,
            "voided_nba_game_ids": [],
        }
    ]
    assert support.pick_state(cli.engine, cli.pick).status == "won"
    assert [event.name for event in cli.publisher.inner.published] == [settlement.PICKS_SETTLED]
    # At publish time the settlement was committed (visible to another
    # connection) and the lock already released.
    assert cli.publisher.seen == [("won", True)]


def test_settle_recheck_season_re_examines_an_older_pick(cli, capsys):
    assert _main(["settle"]) in (0, None)
    support.change_result(cli.engine, GAME, home_score=95, away_score=99)
    db_clock.set_clock(cli.engine, LOCK + timedelta(days=60))
    capsys.readouterr()

    assert _main(["settle"]) in (0, None)
    assert json.loads(capsys.readouterr().out)["users"] == []
    assert support.pick_state(cli.engine, cli.pick).status == "won"

    assert _main(["settle", "--recheck-season", "2026-27"]) in (0, None)
    out = json.loads(capsys.readouterr().out)
    assert out["picks_corrected"] == 1
    assert support.pick_state(cli.engine, cli.pick).status == "lost"
    assert [row[1] for row in support.ledger_of(cli.engine, cli.pick)] == [10, -10]


def test_settle_while_locked_says_already_running_and_exits_1(cli, capsys):
    key = settlement.PREDICTIONS_LOCK_KEY
    with cli.engine.connect() as conn:
        conn.execute(text("SELECT pg_advisory_lock(:k)"), {"k": key})
        try:
            code = _main(["settle"])
        finally:
            conn.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": key})

    assert code == 1
    captured = capsys.readouterr()
    assert "already running" in captured.out + captured.err
    assert support.pick_state(cli.engine, cli.pick).status == "open"
    assert support.ledger_count(cli.engine) == 0
    assert cli.publisher.inner.published == []


def test_a_failure_message_never_prints_the_database_url(cli, capsys, monkeypatch):
    url = cli.url

    def _fails(session, **_kwargs):
        raise RuntimeError(f"could not settle against {url}")

    monkeypatch.setattr(settlement, "run", _fails)

    code = _main(["settle"])

    assert code not in (0, None)
    captured = capsys.readouterr()
    output = captured.out + captured.err
    assert "could not settle against" in output
    assert "[redacted]" in output
    assert url not in output
    assert "test:test@" not in output
    assert support.pick_state(cli.engine, cli.pick).status == "open"
    assert cli.publisher.inner.published == []


def test_an_unknown_command_exits_2(cli, capsys):
    assert _main(["frobnicate"]) == 2
    assert support.pick_state(cli.engine, cli.pick).status == "open"
