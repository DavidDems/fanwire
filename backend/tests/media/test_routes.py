"""Tests for media/ HTTP routes, per AGENTS.md TDD workflow. Written before
app/media/routes.py, app/media/schemas.py, and app/media/dependencies.py
exist.

Scope note (see this unit's own report for the full reasoning): this only
covers presigned-upload-URL issuance (POST /media/uploads) and a read-back
(GET /media/{media_id}) -- it does NOT implement the S3-event-triggered
processing Lambda that runs ImageUploadPipeline (app.media.pipeline,
covered by tests/media/test_pipeline.py), since that's triggered by a real
S3 event in production which doesn't exist in this local/test setup.

Router isn't wired into app.main yet -- a later unit wires all three
modules' routers (events/users/media) in together. Throwaway local
FastAPI() app + app.dependency_overrides, same pattern as
backend/tests/users/test_routes.py -- overrides get_current_user (rather
than get_current_identity) since these routes only need the resolved User
row, never the raw VerifiedIdentity. get_s3_client is overridden to a
moto-mocked S3 client with the quarantine bucket pre-created, same
mock_aws()/create_bucket pattern as backend/tests/media/test_pipeline.py's
s3_client fixture.

Upload-size-cap unit (this pass): POST /media/uploads switched from a
presigned PUT (which cannot scope an object-size limit) to a presigned
POST (generate_presigned_post), whose policy document enforces both the
~5MB size cap and the exact Content-Type at S3 itself -- see
wiki/CodeContext/Standards/aws-stack.md "Media uploads" and
wiki/CodeContext/Modules/0x04-media.md. CreateUploadResponse grew `fields`
(the form fields the browser must submit alongside the file) and
`max_bytes` (so the client can pre-check before even attempting the
upload); `upload_url` is now the bare POST target, not a presigned PUT
URL. This is a breaking response-shape change with no compatibility shim
(YAGNI) -- the frontend doesn't consume this endpoint yet.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier

import boto3
import pytest
import requests
from fastapi import FastAPI
from fastapi.testclient import TestClient
from moto import mock_aws
from sqlalchemy import event

from app.db import Base, make_engine, make_session_factory
from app.dependencies import get_event_bus, get_session, get_settings
from app.eventbus import InMemoryEventPublisher, PostEventBus
from app.media.dependencies import get_s3_client
from app.media.models import Media, MediaStatus
from app.media.pipeline import ImageUploadPipeline
from app.media.routes import router
from app.settings import Settings
from app.users.dependencies import get_current_user
from app.users.models import User
from tests.clear_tables import clear_tables

QUARANTINE_BUCKET = "fanwire-test-quarantine"


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


@pytest.fixture()
def s3_client():
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=QUARANTINE_BUCKET)
        yield client


@pytest.fixture()
def app(session_factory, s3_client):
    app = FastAPI()
    app.include_router(router)

    def _get_session_override():
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_session] = _get_session_override
    app.dependency_overrides[get_s3_client] = lambda: s3_client
    return app


@pytest.fixture()
def client(app):
    return TestClient(app)


def _make_user(session, *, cognito_sub: str, username: str) -> User:
    user = User(cognito_sub=cognito_sub, username=username, date_of_birth=date(1990, 1, 1))
    session.add(user)
    session.commit()
    return user


def _as_user(app, user: User) -> None:
    app.dependency_overrides[get_current_user] = lambda: user


# --- POST /media/uploads ---------------------------------------------------


def test_create_upload_issues_url_and_creates_media_row(app, client, session_factory):
    with session_factory() as session:
        user = _make_user(session, cognito_sub="sub-up-1", username="uploader_1")
        user_id = user.id
        _as_user(app, user)

    response = client.post("/media/uploads", json={"mime_type": "image/jpeg"})

    assert response.status_code == 201
    body = response.json()
    assert isinstance(body["media_id"], int)
    assert isinstance(body["upload_url"], str) and body["upload_url"].startswith("http")
    assert body["s3_key"] == f"uploads/{body['media_id']}/original.jpg"
    assert body["max_bytes"] == ImageUploadPipeline.MAX_SIZE_BYTES
    assert isinstance(body["fields"], dict)
    assert body["fields"]["Content-Type"] == "image/jpeg"
    assert body["fields"]["key"] == body["s3_key"]
    assert "policy" in body["fields"]

    with session_factory() as session:
        media = session.get(Media, body["media_id"])
        assert media is not None
        assert media.uploader_id == user_id
        assert media.status == MediaStatus.UPLOADED
        assert media.s3_key_quarantine == body["s3_key"]


def test_authenticated_unrelated_user_creates_media_owned_by_self(app, client, session_factory):
    with session_factory() as session:
        existing_owner = _make_user(session, cognito_sub="sub-existing-owner", username="owner")
        unrelated = _make_user(session, cognito_sub="sub-unrelated-uploader", username="other")
        existing_owner_id = existing_owner.id
        unrelated_id = unrelated.id
    _as_user(app, unrelated)

    response = client.post("/media/uploads", json={"mime_type": "image/jpeg"})

    assert response.status_code == 201
    media_id = response.json()["media_id"]
    with session_factory() as session:
        media = session.get(Media, media_id)
        assert media is not None
        assert media.uploader_id == unrelated_id
        assert media.uploader_id != existing_owner_id
        assert media.status == MediaStatus.UPLOADED


def test_create_upload_policy_enforces_size_cap_and_content_type(app, client, session_factory):
    with session_factory() as session:
        user = _make_user(session, cognito_sub="sub-up-3", username="uploader_3")
        _as_user(app, user)

    response = client.post("/media/uploads", json={"mime_type": "image/png"})

    assert response.status_code == 201
    body = response.json()
    policy_json = base64.b64decode(body["fields"]["policy"])
    policy = json.loads(policy_json)

    conditions = policy["conditions"]

    def _has_condition(predicate) -> bool:
        return any(predicate(c) for c in conditions)

    assert _has_condition(
        lambda c: (
            isinstance(c, list)
            and c[0] == "content-length-range"
            and c[1] == 1
            and c[2] == 5 * 1024 * 1024
        )
    )
    assert _has_condition(lambda c: isinstance(c, dict) and c.get("Content-Type") == "image/png")
    assert _has_condition(lambda c: isinstance(c, dict) and c.get("key") == body["s3_key"])


def test_create_upload_s3_policy_rejects_oversized_multipart_post(app, client, session_factory):
    """End-to-end: actually POST to the presigned URL with an over-limit
    file and confirm S3 (moto) rejects it via the policy's
    content-length-range condition, not just that we asked for one.

    moto's S3 backend does enforce presigned-POST policy conditions
    (including content-length-range) on the raw multipart upload -- this
    was confirmed empirically while building this test, not assumed.
    """
    with session_factory() as session:
        user = _make_user(session, cognito_sub="sub-up-4", username="uploader_4")
        _as_user(app, user)

    response = client.post("/media/uploads", json={"mime_type": "image/jpeg"})
    body = response.json()

    oversized = b"x" * (ImageUploadPipeline.MAX_SIZE_BYTES + 1)
    upload_response = requests.post(
        body["upload_url"],
        data=body["fields"],
        files={"file": ("original.jpg", oversized, "image/jpeg")},
        timeout=10,
    )

    assert upload_response.status_code >= 400


def test_create_upload_rejects_disallowed_mime_type_and_persists_no_row(
    app, client, session_factory
):
    with session_factory() as session:
        user = _make_user(session, cognito_sub="sub-up-2", username="uploader_2")
        _as_user(app, user)

    response = client.post("/media/uploads", json={"mime_type": "image/svg+xml"})

    assert response.status_code == 400
    with session_factory() as session:
        assert session.query(Media).count() == 0


def test_anonymous_upload_returns_401_without_row_or_presigned_request(
    app, client, session_factory, s3_client, monkeypatch
):
    presign_calls = []
    real_generate_presigned_post = s3_client.generate_presigned_post

    def record_presign(*args, **kwargs):
        presign_calls.append((args, kwargs))
        return real_generate_presigned_post(*args, **kwargs)

    monkeypatch.setattr(s3_client, "generate_presigned_post", record_presign)

    response = client.post("/media/uploads", json={"mime_type": "image/jpeg"})

    assert response.status_code == 401
    assert presign_calls == []
    with session_factory() as session:
        assert session.query(Media).count() == 0
    assert s3_client.list_objects_v2(Bucket=QUARANTINE_BUCKET).get("KeyCount", 0) == 0


# --- GET /media/{media_id} --------------------------------------------------


def test_concurrent_uploads_record_the_observed_limit_and_persisted_rows(
    app, session_factory, s3_client, monkeypatch
):
    """Match issued upload slots to rows and local presigning, without events.

    Complete-schema user-row fences remain active with dormant lifecycle
    settings. A burst sample does not establish a universal maximum.
    """
    per_minute, per_hour = 5, 20
    settings = Settings(
        database_url="postgresql+psycopg://unused",
        _env_file=None,
        cognito_region="ca-central-1",
        cognito_user_pool_id="ca-central-1_concurrency",
        cognito_app_client_id="fixture-client",
        account_lifecycle_enabled=False,
        account_lifecycle_cutover_at=None,
        media_quarantine_bucket=QUARANTINE_BUCKET,
        media_upload_rate_limit_per_minute=per_minute,
        media_upload_rate_limit_per_hour=per_hour,
    )
    app.dependency_overrides[get_settings] = lambda: settings
    monkeypatch.setattr("app.users.lifecycle._settings", lambda: settings)
    publisher = InMemoryEventPublisher()
    app.dependency_overrides[get_event_bus] = lambda: PostEventBus(publisher)
    original_presign = s3_client.generate_presigned_post
    presigned_keys = []

    def record_presign(**kwargs):
        result = original_presign(**kwargs)
        presigned_keys.append(kwargs["Key"])
        return result

    monkeypatch.setattr(s3_client, "generate_presigned_post", record_presign)
    with session_factory() as session:
        user = _make_user(session, cognito_sub="sub-concurrent-upload", username="burst_uploader")
        user_id = user.id
    _as_user(app, user)
    request_count = 20
    barrier = Barrier(request_count)

    def send(_index: int) -> tuple[int, int | None]:
        with TestClient(app) as concurrent_client:
            barrier.wait(timeout=15)
            response = concurrent_client.post("/media/uploads", json={"mime_type": "image/jpeg"})
            return response.status_code, response.json().get("media_id")

    with ThreadPoolExecutor(max_workers=request_count) as executor:
        results = list(executor.map(send, range(request_count)))

    statuses = [status for status, _media_id in results]
    accepted_ids = {media_id for status, media_id in results if status == 201}
    accepted = statuses.count(201)
    with session_factory() as session:
        media_rows = session.query(Media).filter(Media.uploader_id == user_id).all()
    print(
        "TRACK50-001 POST /media/uploads concurrent result: "
        f"lifecycle=dormant, schema=complete; per-minute={per_minute}, per-hour={per_hour}; "
        f"requests={request_count}, successful={accepted}, stored={len(media_rows)}, "
        f"statuses={dict(sorted(Counter(statuses).items()))}"
    )
    assert all(status in (201, 429) for status in statuses), statuses
    assert accepted >= per_minute
    assert len(accepted_ids) == accepted
    assert len(media_rows) == accepted
    assert {media.id for media in media_rows} == accepted_ids
    assert all(media.status == MediaStatus.UPLOADED for media in media_rows)
    assert len(presigned_keys) == accepted
    assert set(presigned_keys) == {media.s3_key_quarantine for media in media_rows}
    assert publisher.published == []

    with TestClient(app) as sequential_client:
        refused = sequential_client.post("/media/uploads", json={"mime_type": "image/jpeg"})
    assert refused.status_code == 429
    with session_factory() as session:
        assert session.query(Media).filter(Media.uploader_id == user_id).count() == accepted
    assert len(presigned_keys) == accepted
    assert publisher.published == []


def test_get_media_returns_200_for_owning_uploader(app, client, session_factory):
    with session_factory() as session:
        user = _make_user(session, cognito_sub="sub-get-1", username="getter_1")
        _as_user(app, user)

    create_response = client.post("/media/uploads", json={"mime_type": "image/png"})
    media_id = create_response.json()["media_id"]

    response = client.get(f"/media/{media_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == media_id
    assert body["status"] == "uploaded"
    assert body["s3_key_public"] is None
    assert body["s3_key_thumbnail"] is None


def test_get_media_returns_404_for_a_different_users_media(app, client, session_factory):
    with session_factory() as session:
        owner = _make_user(session, cognito_sub="sub-owner", username="owner_user")
        other = _make_user(session, cognito_sub="sub-other", username="other_user")

    _as_user(app, owner)
    create_response = client.post("/media/uploads", json={"mime_type": "image/jpeg"})
    media_id = create_response.json()["media_id"]

    _as_user(app, other)
    response = client.get(f"/media/{media_id}")

    assert response.status_code == 404


def test_get_media_returns_404_for_nonexistent_id(app, client, session_factory):
    with session_factory() as session:
        user = _make_user(session, cognito_sub="sub-none", username="none_user")
        _as_user(app, user)

    response = client.get("/media/999999")

    assert response.status_code == 404


def test_anonymous_media_status_request_returns_401_without_disclosing_media(
    app, client, session_factory
):
    with session_factory() as session:
        owner = _make_user(session, cognito_sub="sub-anon-media-owner", username="anon_owner")
        media = Media(
            uploader_id=owner.id,
            status=MediaStatus.UPLOADED,
            s3_key_quarantine="uploads/private/original.jpg",
        )
        session.add(media)
        session.commit()
        media_id = media.id

    response = client.get(f"/media/{media_id}")

    assert response.status_code == 401
    assert "uploads/private/original.jpg" not in response.text
    with session_factory() as session:
        stored = session.get(Media, media_id)
        assert stored is not None
        assert stored.status == MediaStatus.UPLOADED
        assert stored.s3_key_quarantine == "uploads/private/original.jpg"


def test_media_status_binds_path_id_without_starting_a_process(
    app, client, session_factory, monkeypatch
):
    with session_factory() as session:
        owner = _make_user(
            session, cognito_sub="sub-bound-media-owner", username="bound_media_owner"
        )
        media = Media(
            uploader_id=owner.id,
            status=MediaStatus.UPLOADED,
            s3_key_quarantine="uploads/bound/original.jpg",
        )
        session.add(media)
        session.commit()
        media_id = media.id
    _as_user(app, owner)

    def forbidden_process(*args, **kwargs):
        raise AssertionError("an API request must not launch a process")

    for name in ("Popen", "run", "call", "check_call", "check_output"):
        monkeypatch.setattr(subprocess, name, forbidden_process)
    monkeypatch.setattr(os, "system", forbidden_process)

    engine = session_factory.kw["bind"]
    seen: list[tuple[str, object]] = []

    def record(conn, cursor, statement, parameters, context, executemany):
        seen.append((statement, parameters))

    event.listen(engine, "before_cursor_execute", record)
    try:
        response = client.get(f"/media/{media_id}")
    finally:
        event.remove(engine, "before_cursor_execute", record)

    assert response.status_code == 200
    media_queries = [
        (statement, parameters)
        for statement, parameters in seen
        if "from media" in statement.lower() and "id" in statement.lower()
    ]
    assert media_queries

    assert any(
        isinstance(parameters, dict)
        and any(
            value == media_id and f"%({name})s" in statement for name, value in parameters.items()
        )
        for statement, parameters in media_queries
    )
