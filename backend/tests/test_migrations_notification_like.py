"""Brief 52 deliverable 5, decision 2 (ADR 0055): the Alembic revision that adds
the `like` notification type.

notification_type stores member NAMES, so the label is 'LIKE'. The upgrade adds
it with ALTER TYPE ... ADD VALUE IF NOT EXISTS and adds nothing that names it
(Postgres refuses to use a new label in the transaction that adds it); no new
index is added (a unique key is not possible without naming the label or a
second column; the consumer serialises on the post row instead, ADR 0055).
downgrade() deletes the LIKE rows and rebuilds the type without the label, and
keeps the other types' rows and the picks_settled schema. The revision is found
by its file, so no literal id is pinned.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text

from alembic import command
from app.db import make_engine

_BACKEND_DIR = Path(__file__).resolve().parents[1]


def _config() -> Config:
    return Config(str(_BACKEND_DIR / "alembic.ini"))


def _revision() -> str:
    """The one revision whose docstring says it adds the like notification type."""
    script = ScriptDirectory.from_config(_config())
    found = [
        rev.revision
        for rev in script.walk_revisions()
        if "add the like notification type" in (rev.doc or "")
    ]
    assert len(found) == 1, found
    return found[0]


def _parent() -> str:
    revision = ScriptDirectory.from_config(_config()).get_revision(_revision())
    assert revision is not None
    assert isinstance(revision.down_revision, str), revision.down_revision
    return revision.down_revision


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


def _enum_labels(engine) -> set[str]:
    with engine.connect() as conn:
        return set(
            conn.execute(
                text(
                    "SELECT e.enumlabel FROM pg_enum e "
                    "JOIN pg_type t ON t.oid = e.enumtypid WHERE t.typname = 'notification_type'"
                )
            ).scalars()
        )


def _index_names(engine) -> set[str]:
    with engine.connect() as conn:
        return set(
            conn.execute(
                text("SELECT indexname FROM pg_indexes WHERE tablename = 'notifications'")
            ).scalars()
        )


def _seed_user(engine, name: str) -> int:
    with engine.begin() as conn:
        return conn.execute(
            text(
                "INSERT INTO users (cognito_sub, username, date_of_birth) "
                "VALUES (:sub, :name, '1990-01-01') RETURNING id"
            ),
            {"sub": f"sub-{name}", "name": name},
        ).scalar_one()


def _insert(engine, user_id: int, type_name: str, **columns) -> None:
    values = {"recipient_user_id": user_id, "actor_user_id": user_id, **columns}
    names = ", ".join(["type", *values])
    params = ", ".join(["CAST(:type AS notification_type)", *(f":{key}" for key in values)])
    with engine.begin() as conn:
        conn.execute(
            text(f"INSERT INTO notifications ({names}) VALUES ({params})"),
            {"type": type_name, **values},
        )


def test_the_revision_exists_with_a_single_parent():
    assert _parent()


def test_the_history_has_a_single_head_and_this_revision_is_in_it():
    script = ScriptDirectory.from_config(_config())
    heads = script.get_heads()

    assert len(heads) == 1, heads
    assert _revision() in {rev.revision for rev in script.walk_revisions("base", heads[0])}


def test_upgrade_adds_the_label_and_keeps_the_others(alembic_config, engine):
    command.upgrade(alembic_config, "head")

    assert {"FOLLOW", "REPLY", "REPOST", "PICKS_SETTLED", "LIKE"} <= _enum_labels(engine)


def test_upgrade_adds_no_index(alembic_config, engine):
    command.upgrade(alembic_config, _parent())
    before = _index_names(engine)

    command.upgrade(alembic_config, _revision())

    assert _index_names(engine) == before


def test_a_like_row_inserts_after_the_upgrade(alembic_config, engine):
    command.upgrade(alembic_config, "head")
    user_id = _seed_user(engine, "mig_like")

    _insert(engine, user_id, "LIKE", reference_id=77)

    with engine.connect() as conn:
        assert conn.execute(text("SELECT type::text, reference_id FROM notifications")).all() == [
            ("LIKE", 77)
        ]


def test_downgrade_removes_the_label_and_its_rows_and_keeps_the_rest(alembic_config, engine):
    command.upgrade(alembic_config, "head")
    user_id = _seed_user(engine, "mig_like_down")
    _insert(engine, user_id, "LIKE", reference_id=77)
    _insert(engine, user_id, "FOLLOW", reference_id=user_id)
    _insert(
        engine,
        user_id,
        "PICKS_SETTLED",
        picks_won=6,
        picks_lost=4,
        picks_voided=0,
        picks_points=68,
    )

    command.downgrade(alembic_config, _parent())

    assert _enum_labels(engine) == {"FOLLOW", "REPLY", "REPOST", "PICKS_SETTLED"}
    with engine.connect() as conn:
        kept = conn.execute(text("SELECT type::text FROM notifications ORDER BY id")).scalars()
        assert sorted(kept) == ["FOLLOW", "PICKS_SETTLED"]


def test_upgrade_after_downgrade_succeeds(alembic_config, engine):
    command.upgrade(alembic_config, "head")
    command.downgrade(alembic_config, _parent())

    command.upgrade(alembic_config, "head")

    assert "LIKE" in _enum_labels(engine)
    assert len(ScriptDirectory.from_config(_config()).get_heads()) == 1
