"""POSTS-011: a user shares their own pick as a post. A fourth data_link type,
{"type": "pick", "ref_id": <picks.id>}, stored as posts.linked_pick_id (a
nullable FK to picks.id, ON DELETE SET NULL, inside the two data-link
CHECKs), validated by app.predictions.service.validate_pick_link through
DataLink.validate_target(session, author_id=...). Written before the
column, the union member or the predictions functions exist.

Spec: .ai/tasks/POSTS-011/task.json. The route harness is
tests/posts/test_data_link.py's (app.main's app; get_session,
get_event_bus, get_moderation_chain and get_token_verifier overridden; a
pass-through moderation chain). The new names -- Post.linked_pick_id,
PickLink, validate_pick_link and the Pick*Error classes -- are only read
inside a test (a keyword, getattr or a local import), so a missing one fails
its own tests, never the module.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError

from app.db import make_session_factory
from app.dependencies import get_event_bus, get_session
from app.eventbus import InMemoryEventPublisher, PostEventBus
from app.main import app as main_app
from app.media.models import Media, MediaStatus
from app.posts import data_link as data_link_module
from app.posts.data_link import DataLink, DataLinkRefused
from app.posts.dependencies import get_moderation_chain
from app.posts.models import Post
from app.posts.moderation import ModerationCheck, ModerationContext
from app.predictions import service as predictions_service
from app.predictions.models import Pick
from app.users.auth import FakeTokenVerifier, VerifiedIdentity
from app.users.dependencies import get_token_verifier
from app.users.service import create_user
from tests.clear_tables import clear_tables
from tests.events.players_support import add_game, add_team, make_players_engine

TOKEN = {"Authorization": "Bearer unchanged-token"}
MISSING = 987_654_321  # no pick has this id
RECENT_AUTH_TIME = int(datetime.now(UTC).timestamp())


class _PassThrough(ModerationCheck):
    def check(self, context: ModerationContext) -> None:
        pass


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_players_engine(postgres_url)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def publisher():
    return InMemoryEventPublisher()


@pytest.fixture()
def app(session_factory, publisher):
    saved = dict(main_app.dependency_overrides)

    def _get_session_override():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    main_app.dependency_overrides[get_session] = _get_session_override
    main_app.dependency_overrides[get_event_bus] = lambda: PostEventBus(publisher)
    main_app.dependency_overrides[get_moderation_chain] = lambda: _PassThrough()
    yield main_app
    main_app.dependency_overrides.clear()
    main_app.dependency_overrides.update(saved)


@pytest.fixture()
def client(app):
    return TestClient(app)


@dataclass(frozen=True)
class Picks:
    """The author, another user, and picks of each kind."""

    author_id: int
    other_id: int
    completed_game: int  # a games.id, for the one-link CHECK
    open: int
    won: int
    lost: int
    void: int
    others_open: int  # another user's open pick


_GAMES = iter(range(22_700_001, 22_800_000))


def _pick(session, user_id: int, team_id: int, status: str) -> int:
    pick = Pick(
        user_id=user_id,
        nba_game_id=next(_GAMES),
        season="2026-27",
        game_date=date(2027, 1, 15),
        picked_side="home",
        picked_team_id=team_id,
        points_if_correct=12,
        status=status,
    )
    session.add(pick)
    session.flush()
    return pick.id


@pytest.fixture()
def picks(session_factory, app) -> Picks:
    with session_factory() as session:
        author = create_user(
            session, cognito_sub="sub-sharer", username="sharer", date_of_birth=date(1990, 1, 1)
        )
        other = create_user(
            session, cognito_sub="sub-rival", username="rival", date_of_birth=date(1990, 1, 1)
        )
        home, away = add_team(session, "BOS"), add_team(session, "NYK")
        game = add_game(session, home=home, away=away, when=date(2024, 1, 10), season="2023-24")
        found = Picks(
            author_id=author.id,
            other_id=other.id,
            completed_game=game.id,
            open=_pick(session, author.id, home.id, "open"),
            won=_pick(session, author.id, home.id, "won"),
            lost=_pick(session, author.id, home.id, "lost"),
            void=_pick(session, author.id, home.id, "void"),
            others_open=_pick(session, other.id, home.id, "open"),
        )
        session.commit()
    app.dependency_overrides[get_token_verifier] = lambda: FakeTokenVerifier(
        VerifiedIdentity(sub="sub-sharer", auth_time=RECENT_AUTH_TIME)
    )
    return found


def _pick_link(pick_id: int) -> dict:
    return {"type": "pick", "ref_id": pick_id}


def _post_count(session_factory) -> int:
    with session_factory() as session:
        return session.scalar(select(func.count()).select_from(Post))


def _linked_pick(session_factory, post_id: int) -> int | None:
    with session_factory() as session:
        return session.get(Post, post_id).linked_pick_id


def _a_post(session_factory, author_id: int, **fields) -> int:
    with session_factory() as session:
        post = Post(author_id=author_id, **fields)
        session.add(post)
        session.commit()
        return post.id


def _processed_media(session_factory, uploader_id: int) -> int:
    with session_factory() as session:
        media = Media(uploader_id=uploader_id, status=MediaStatus.PROCESSED)
        session.add(media)
        session.commit()
        return media.id


def _media_post_id(session_factory, media_id: int) -> int | None:
    with session_factory() as session:
        return session.get(Media, media_id).post_id


class _Spy:
    """Records validate_pick_link's calls and runs the real one (or raises
    `raises`). Installed where the posts/ side could look it up: on
    app.predictions.service, and on app.posts.data_link in case that module
    imports the name."""

    def __init__(self, raises: Exception | None = None) -> None:
        self.calls: list[tuple[object, int, int]] = []
        self.raises = raises
        self.real = getattr(predictions_service, "validate_pick_link", None)

    def __call__(self, session, pick_id, author_id):
        self.calls.append((session, pick_id, author_id))
        if self.raises is not None:
            raise self.raises
        assert self.real is not None, "app.predictions.service has no validate_pick_link"
        return self.real(session, pick_id, author_id)


@pytest.fixture()
def spy_factory(monkeypatch):
    def install(raises: Exception | None = None) -> _Spy:
        spy = _Spy(raises)
        monkeypatch.setattr(predictions_service, "validate_pick_link", spy, raising=False)
        monkeypatch.setattr(data_link_module, "validate_pick_link", spy, raising=False)
        return spy

    return install


def _error(name: str) -> type[Exception]:
    error = getattr(predictions_service, name, None)
    assert isinstance(error, type), f"app.predictions.service has no {name}"
    return error


# -------------------------------------------------- the DataLink mapping


def test_a_pick_link_is_stored_in_linked_pick_id_alone():
    assert DataLink(type="pick", ref_id=7).columns(object()) == {"linked_pick_id": 7}  # type: ignore[arg-type]


def test_from_columns_reads_a_pick_link_back():
    link = DataLink.from_columns(
        linked_game_id=None,
        linked_player_game_stats_id=None,
        linked_player_id=None,
        linked_player_scope=None,
        linked_pick_id=7,
    )

    assert link == DataLink(type="pick", ref_id=7)


def test_from_columns_with_no_pick_is_unchanged():
    assert (
        DataLink.from_columns(
            linked_game_id=None,
            linked_player_game_stats_id=None,
            linked_player_id=None,
            linked_player_scope=None,
            linked_pick_id=None,
        )
        is None
    )
    assert DataLink.from_columns(
        linked_game_id=3,
        linked_player_game_stats_id=None,
        linked_player_id=None,
        linked_player_scope=None,
        linked_pick_id=None,
    ) == DataLink(type="game_final", ref_id=3)


def test_post_data_link_passes_the_pick_column():
    assert Post(author_id=1, text="mine", linked_pick_id=7).data_link == DataLink(
        type="pick", ref_id=7
    )


def test_validate_target_hands_the_pick_and_author_to_validate_pick_link(spy_factory):
    spy = spy_factory(raises=None)
    spy.real = lambda *args: None
    session = object()

    DataLink(type="pick", ref_id=5).validate_target(session, author_id=9)  # type: ignore[arg-type]

    assert spy.calls == [(session, 5, 9)]


@pytest.mark.parametrize(
    ("error", "code"),
    [
        ("PickNotFoundError", "link_target_not_found"),
        ("PickNotYoursError", "pick_not_yours"),
        ("PickVoidError", "pick_void"),
    ],
)
def test_validate_target_maps_each_pick_refusal_to_its_code(spy_factory, error, code):
    spy_factory(raises=_error(error)())

    with pytest.raises(DataLinkRefused) as refused:
        DataLink(type="pick", ref_id=5).validate_target(object(), author_id=9)  # type: ignore[arg-type]

    assert refused.value.code == code


def test_the_pick_link_errors_share_one_base():
    base = _error("PickLinkError")
    for name in ("PickNotFoundError", "PickNotYoursError", "PickVoidError"):
        assert issubclass(_error(name), base), name


# --------------------------------------------------------- the request shape


def test_pick_link_builds_a_pick_data_link():
    from app.posts.schemas import PickLink

    assert PickLink.model_validate({"type": "pick", "ref_id": 4}).to_link() == DataLink(
        type="pick", ref_id=4
    )


def test_data_link_out_admits_a_pick_with_scope_null():
    from app.posts.schemas import DataLinkOut

    out = DataLinkOut.model_validate({"type": "pick", "ref_id": 4, "scope": None})

    assert out.model_dump() == {"type": "pick", "ref_id": 4, "scope": None}


@pytest.mark.parametrize(
    "data_link",
    [
        {"type": "pick", "ref_id": 1, "scope": "regular"},
        {"type": "pick", "ref_id": 1, "scope": None},
        {"type": "pick", "ref_id": 1, "season": "2026-27"},
        {"type": "pick", "ref_id": 0},
        {"type": "pick"},
    ],
    ids=["scope", "null_scope", "extra_key", "zero_ref_id", "no_ref_id"],
)
def test_a_malformed_pick_link_answers_pydantics_422(
    client, picks, session_factory, publisher, data_link
):
    response = client.post(
        "/posts", json={"text": "my pick", "data_link": data_link}, headers=TOKEN
    )

    assert response.status_code == 422, response.text
    assert isinstance(response.json()["detail"], list)
    assert _post_count(session_factory) == 0
    assert publisher.published == []


# --------------------------------------------------------------- a valid pick


@pytest.mark.parametrize("status", ["open", "won", "lost"])
def test_the_authors_own_pick_answers_201_and_stores_linked_pick_id(
    client, picks, session_factory, status
):
    pick_id = getattr(picks, status)

    response = client.post(
        "/posts", json={"text": "my pick", "data_link": _pick_link(pick_id)}, headers=TOKEN
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["data_link"] == {"type": "pick", "ref_id": pick_id, "scope": None}
    assert _linked_pick(session_factory, body["id"]) == pick_id
    fetched = client.get(f"/posts/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["data_link"] == {"type": "pick", "ref_id": pick_id, "scope": None}


def test_a_pick_post_stores_no_other_link_column(client, picks, session_factory):
    response = client.post(
        "/posts", json={"text": "my pick", "data_link": _pick_link(picks.open)}, headers=TOKEN
    )

    assert response.status_code == 201, response.text
    with session_factory() as session:
        post = session.get(Post, response.json()["id"])
        assert (
            post.linked_game_id,
            post.linked_player_game_stats_id,
            post.linked_player_id,
            post.linked_player_scope,
            post.linked_line_game_id,
        ) == (None, None, None, None, None)


def test_the_facade_passes_the_author_to_validate_pick_link(client, picks, spy_factory):
    spy = spy_factory()

    response = client.post(
        "/posts", json={"text": "my pick", "data_link": _pick_link(picks.won)}, headers=TOKEN
    )

    assert response.status_code == 201, response.text
    assert [(pick_id, author_id) for _, pick_id, author_id in spy.calls] == [
        (picks.won, picks.author_id)
    ]


# ------------------------------------------------------------- a refused pick


@pytest.mark.parametrize(
    ("case", "code"),
    [
        ("missing", "link_target_not_found"),
        ("others_open", "pick_not_yours"),
        ("void", "pick_void"),
    ],
)
def test_a_refused_pick_answers_422_with_its_code_and_writes_nothing(
    client, picks, session_factory, publisher, case, code
):
    pick_id = MISSING if case == "missing" else getattr(picks, case)
    media_id = _processed_media(session_factory, picks.author_id)

    response = client.post(
        "/posts",
        json={"text": "my pick", "data_link": _pick_link(pick_id), "media_ids": [media_id]},
        headers=TOKEN,
    )

    assert response.status_code == 422, response.text
    assert response.json() == {"detail": code}
    assert _post_count(session_factory) == 0
    assert _media_post_id(session_factory, media_id) is None
    assert publisher.published == []


# -------------------------------------------- the post-level rules come first


def test_a_pick_link_on_a_reply_answers_data_link_on_reply_without_validating(
    client, picks, session_factory, publisher, spy_factory
):
    parent = _a_post(session_factory, picks.author_id, text="the original")
    spy = spy_factory()

    response = client.post(
        "/posts",
        json={
            "text": "my reply",
            "is_reply": True,
            "parent_post_id": parent,
            "data_link": _pick_link(picks.open),
        },
        headers=TOKEN,
    )

    assert response.status_code == 422, response.text
    assert response.json() == {"detail": "data_link_on_reply"}
    assert spy.calls == []
    assert _post_count(session_factory) == 1
    assert publisher.published == []


@pytest.mark.parametrize("text", [None, ""])
def test_a_pick_link_on_a_plain_repost_answers_data_link_needs_quote_text(
    client, picks, session_factory, publisher, text
):
    original = _a_post(session_factory, picks.other_id, text="the original")

    response = client.post(
        "/posts",
        json={
            "text": text,
            "is_repost": True,
            "original_post_id": original,
            "data_link": _pick_link(picks.open),
        },
        headers=TOKEN,
    )

    assert response.status_code == 422, response.text
    assert response.json() == {"detail": "data_link_needs_quote_text"}
    assert _post_count(session_factory) == 1
    assert publisher.published == []


def test_a_quote_repost_with_a_pick_link_answers_201(client, picks, session_factory):
    original = _a_post(session_factory, picks.other_id, text="the original")

    response = client.post(
        "/posts",
        json={
            "text": "called it",
            "is_repost": True,
            "original_post_id": original,
            "data_link": _pick_link(picks.won),
        },
        headers=TOKEN,
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["original_post_id"] == original
    assert body["data_link"] == {"type": "pick", "ref_id": picks.won, "scope": None}
    assert _linked_pick(session_factory, body["id"]) == picks.won


def test_a_pick_link_and_a_processed_image_are_both_stored(client, picks, session_factory):
    media_id = _processed_media(session_factory, picks.author_id)

    response = client.post(
        "/posts",
        json={"text": "my pick", "data_link": _pick_link(picks.lost), "media_ids": [media_id]},
        headers=TOKEN,
    )

    assert response.status_code == 201, response.text
    post_id = response.json()["id"]
    assert _media_post_id(session_factory, media_id) == post_id
    assert _linked_pick(session_factory, post_id) == picks.lost


# --------------------------------------------------------------- the database


def test_the_model_declares_the_column_fk_index_and_checks():
    table = Post.__table__
    column = table.c["linked_pick_id"]
    assert column.nullable
    [fk] = column.foreign_keys
    assert fk.target_fullname == "picks.id"
    assert fk.ondelete == "SET NULL"
    assert fk.name == "fk_posts_linked_pick_id_picks"
    index = next(i for i in table.indexes if i.name == "ix_posts_linked_pick_id")
    assert [c.name for c in index.columns] == ["linked_pick_id"]
    assert "linked_pick_id IS NOT NULL" in str(index.dialect_options["postgresql"]["where"])
    checks = {
        c.name: str(c.sqltext) for c in table.constraints if c.name and c.name.startswith("ck_")
    }
    assert (
        "num_nonnulls(linked_game_id, linked_player_game_stats_id, linked_player_id, "
        "linked_pick_id) <= 1"
    ) == checks["ck_posts_one_data_link"]
    assert "AND linked_pick_id IS NULL" in checks["ck_posts_no_data_link_on_reply"]


def _insert(session_factory, author_id: int, **fields) -> None:
    with session_factory() as session:
        session.add(Post(author_id=author_id, text="a post", **fields))
        session.commit()


def test_a_post_stores_a_pick_link_directly(picks, session_factory):
    post_id = _a_post(session_factory, picks.author_id, text="mine", linked_pick_id=picks.open)

    assert _linked_pick(session_factory, post_id) == picks.open


@pytest.mark.parametrize("violation", ["pick_and_game", "pick_on_reply", "unknown_pick"])
def test_a_direct_insert_that_breaks_a_pick_constraint_raises_integrity_error(
    picks, session_factory, violation
):
    parent = _a_post(session_factory, picks.author_id, text="the original")
    fields = {
        "pick_and_game": {"linked_pick_id": picks.open, "linked_game_id": picks.completed_game},
        "pick_on_reply": {
            "is_reply": True,
            "parent_post_id": parent,
            "linked_pick_id": picks.open,
        },
        "unknown_pick": {"linked_pick_id": MISSING},
    }[violation]

    with pytest.raises(IntegrityError):
        _insert(session_factory, picks.author_id, **fields)


def test_deleting_the_pick_sets_the_posts_link_to_null(picks, session_factory):
    post_id = _a_post(session_factory, picks.author_id, text="mine", linked_pick_id=picks.open)

    with session_factory() as session:
        session.execute(delete(Pick).where(Pick.id == picks.open))
        session.commit()

    with session_factory() as session:
        post = session.get(Post, post_id)
        assert post is not None
        assert post.linked_pick_id is None
        assert post.text == "mine"
