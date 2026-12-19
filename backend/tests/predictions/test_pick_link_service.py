"""POSTS-011: predictions/' two functions for a shared pick, the only ones
posts/ and feed/ call.

- validate_pick_link(session, pick_id, author_id) -> None raises
  PickNotFoundError (no such pick), PickNotYoursError (another user's) or
  PickVoidError (status void), all PickLinkError; an open, won or lost pick
  of the author's passes.
- pick_previews(session, pick_ids) -> dict[int, PickPreview]: a frozen
  PickPreview per existing pick, its teams from one
  app.events.service.game_outcomes call (TeamRef, or None when events/ knows
  no teams for the game), its status read live; missing ids absent. The same
  number of statements for 1 id as for 20 ids over 20 games, at most one
  picks query plus game_outcomes' own two, and none reads a posts/ or
  users/ table.

Spec: .ai/tasks/POSTS-011/task.json. Written before either function exists:
each is read from app.predictions.service inside the test.
"""

from __future__ import annotations

import dataclasses
import re
from datetime import UTC, date, datetime

import pytest
from sqlalchemy import event

from app.db import make_session_factory
from app.events.service import TeamRef
from app.predictions import service
from tests.events.eras_support import ERAS_READ
from tests.predictions import support

CREATED = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)
SCHEDULED_GAME = 22_600_501
FINAL_GAME = 22_600_502
TBD_GAME = 22_600_503  # a schedule row with no teams decided yet
UNKNOWN_GAME = 22_600_504  # neither a games nor a scheduled_games row

_PREVIEW_FIELDS = (
    "pick_id",
    "user_id",
    "nba_game_id",
    "season",
    "game_date",
    "picked_side",
    "picked_team_id",
    "home_team",
    "away_team",
    "points_if_correct",
    "status",
)
_OTHER_MODULES_TABLES = re.compile(r"\b(posts|users)\b", re.IGNORECASE)


def _function(name: str):
    found = getattr(service, name, None)
    assert callable(found), f"app.predictions.service has no {name}"
    return found


def _error(name: str) -> type[Exception]:
    error = getattr(service, name, None)
    assert isinstance(error, type), f"app.predictions.service has no {name}"
    return error


@pytest.fixture(scope="module")
def db(postgres_url):
    db = support.create_schema(postgres_url)
    yield db
    support.drop_schema(db)


@pytest.fixture()
def world(db):
    support.reset(db.engine)
    home, away = support.add_teams(db.engine)
    owner = support.add_user(db.engine, "owner")
    other = support.add_user(db.engine, "other")
    return {
        "engine": db.engine,
        "home": home,
        "away": away,
        "owner": owner.id,
        "other": other.id,
        "factory": make_session_factory(db.engine),
    }


def _pick(
    world,
    *,
    user: str = "owner",
    game: int = SCHEDULED_GAME,
    status: str = "open",
    side: str = "home",
) -> int:
    return support.add_pick(
        world["engine"],
        user_id=world[user],
        nba_game_id=game,
        team_id=world["home"] if side == "home" else world["away"],
        updated_at=CREATED,
        status=status,
        side=side,
        season="2026-27",
        game_date=date(2027, 1, 15),
    )


# ---------------------------------------------------------------- the errors


def test_the_three_errors_are_pick_link_errors():
    base = _error("PickLinkError")
    assert issubclass(base, Exception)
    for name in ("PickNotFoundError", "PickNotYoursError", "PickVoidError"):
        assert issubclass(_error(name), base), name
    assert (
        len({_error(n) for n in ("PickNotFoundError", "PickNotYoursError", "PickVoidError")}) == 3
    )


# --------------------------------------------------------- validate_pick_link


@pytest.mark.parametrize("status", ["open", "won", "lost"])
def test_the_authors_own_live_pick_passes(world, status):
    pick_id = _pick(world, status=status)

    with world["factory"]() as session:
        assert _function("validate_pick_link")(session, pick_id, world["owner"]) is None


def test_a_missing_pick_raises_pick_not_found(world):
    with world["factory"]() as session, pytest.raises(_error("PickNotFoundError")):
        _function("validate_pick_link")(session, 987_654_321, world["owner"])


def test_another_users_pick_raises_pick_not_yours(world):
    pick_id = _pick(world, user="other")

    with world["factory"]() as session, pytest.raises(_error("PickNotYoursError")):
        _function("validate_pick_link")(session, pick_id, world["owner"])


def test_a_void_pick_raises_pick_void(world):
    pick_id = _pick(world, status="void")

    with world["factory"]() as session, pytest.raises(_error("PickVoidError")):
        _function("validate_pick_link")(session, pick_id, world["owner"])


# -------------------------------------------------------------- pick_previews


def test_a_preview_is_a_frozen_pick_preview_with_every_field(world):
    support.add_scheduled(
        world["engine"],
        SCHEDULED_GAME,
        datetime(2027, 1, 15, 19, 30),
        home=world["home"],
        away=world["away"],
    )
    pick_id = _pick(world, side="away")

    with world["factory"]() as session:
        previews = _function("pick_previews")(session, [pick_id])

    assert set(previews) == {pick_id}
    preview = previews[pick_id]
    assert type(preview).__name__ == "PickPreview"
    assert dataclasses.is_dataclass(preview)
    assert tuple(f.name for f in dataclasses.fields(preview)) == _PREVIEW_FIELDS
    with pytest.raises(dataclasses.FrozenInstanceError):
        preview.status = "won"  # type: ignore[misc]
    assert dataclasses.asdict(preview) == {
        "pick_id": pick_id,
        "user_id": world["owner"],
        "nba_game_id": SCHEDULED_GAME,
        "season": "2026-27",
        "game_date": date(2027, 1, 15),
        "picked_side": "away",
        "picked_team_id": world["away"],
        "home_team": {"id": world["home"], "name": "Celtics", "abbreviation": "BOS"},
        "away_team": {"id": world["away"], "name": "Knicks", "abbreviation": "NYK"},
        "points_if_correct": 10,
        "status": "open",
    }
    assert preview.home_team == TeamRef(id=world["home"], name="Celtics", abbreviation="BOS")
    assert isinstance(preview.away_team, TeamRef)


def test_a_final_games_teams_come_from_the_stored_game(world):
    support.add_final(
        world["engine"],
        FINAL_GAME,
        datetime(2027, 1, 15, 19, 30),
        home=world["away"],
        away=world["home"],
    )
    pick_id = _pick(world, game=FINAL_GAME, status="won")

    with world["factory"]() as session:
        preview = _function("pick_previews")(session, [pick_id])[pick_id]

    assert preview.home_team == TeamRef(id=world["away"], name="Knicks", abbreviation="NYK")
    assert preview.away_team == TeamRef(id=world["home"], name="Celtics", abbreviation="BOS")
    assert preview.status == "won"


@pytest.mark.parametrize("game", [TBD_GAME, UNKNOWN_GAME], ids=["teams_undecided", "unknown"])
def test_teams_are_none_when_events_knows_none_for_the_game(world, game):
    if game == TBD_GAME:
        support.add_scheduled(
            world["engine"], TBD_GAME, datetime(2027, 4, 20), home=None, away=None, time_tbd=True
        )
    pick_id = _pick(world, game=game)

    with world["factory"]() as session:
        preview = _function("pick_previews")(session, [pick_id])[pick_id]

    assert preview.home_team is None
    assert preview.away_team is None
    assert preview.nba_game_id == game


def test_missing_ids_are_absent(world):
    pick_id = _pick(world)

    with world["factory"]() as session:
        previews = _function("pick_previews")(session, [pick_id, 987_654_321])

    assert set(previews) == {pick_id}


def test_no_ids_give_an_empty_dict(world):
    with world["factory"]() as session:
        assert _function("pick_previews")(session, []) == {}


def test_the_status_is_read_live(world):
    pick_id = _pick(world)
    with world["factory"]() as session:
        assert _function("pick_previews")(session, [pick_id])[pick_id].status == "open"

    support.set_status(world["engine"], pick_id, "lost")

    with world["factory"]() as session:
        assert _function("pick_previews")(session, [pick_id])[pick_id].status == "lost"


def _counted(engine, call) -> tuple[object, list[str]]:
    statements: list[str] = []

    def _record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", _record)
    try:
        result = call()
    finally:
        event.remove(engine, "before_cursor_execute", _record)
    return result, statements


def _twenty_games(world) -> list[int]:
    """20 picks of the owner, on 20 games: ten scheduled, ten final."""
    ids = []
    for i in range(20):
        game = 22_610_001 + i
        if i % 2:
            support.add_final(
                world["engine"],
                game,
                datetime(2027, 1, 1 + i, 19, 30),
                home=world["home"],
                away=world["away"],
            )
        else:
            support.add_scheduled(
                world["engine"],
                game,
                datetime(2027, 2, 1 + i, 19, 30),
                home=world["home"],
                away=world["away"],
            )
        ids.append(_pick(world, game=game, status="won" if i % 2 else "open"))
    return ids


def test_1_and_20_ids_issue_the_same_number_of_statements(world):
    ids = _twenty_games(world)
    pick_previews = _function("pick_previews")

    counts = {}
    for chosen in (ids[:1], ids):
        with world["factory"]() as session:
            previews, statements = _counted(
                world["engine"], lambda s=session, c=chosen: pick_previews(s, c)
            )
        assert set(previews) == set(chosen)
        assert all(p.home_team is not None for p in previews.values())
        counts[len(chosen)] = len(statements)

    assert counts[20] == counts[1]
    # One picks query plus game_outcomes' own two and (EVENTS-026) the eras read.
    assert counts[20] <= 3 + ERAS_READ, counts


def test_previews_read_no_posts_or_users_table(world):
    ids = _twenty_games(world)

    with world["factory"]() as session:
        _, statements = _counted(world["engine"], lambda: _function("pick_previews")(session, ids))

    assert statements
    assert [s for s in statements if _OTHER_MODULES_TABLES.search(s)] == []
