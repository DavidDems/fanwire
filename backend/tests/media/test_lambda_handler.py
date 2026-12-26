"""Tests for app.media.lambda_handler.handler -- the media-processing
Lambda, per AGENTS.md TDD workflow. Written before app/media/
lambda_handler.py exists.

Triggered by the media-scan-result SQS queue (batch size 1,
reportBatchItemFailures: true, infra/lib/app-stack.ts's
`MediaScanResultTrigger`), each record wrapping a real "GuardDuty Malware
Protection Object Scan Result" EventBridge event (fixtures: tests/fixtures/
media_scan_result_{clean,threats_found,unknown_status}_sqs_event.json).

All three fixture quarantine objects hold a *valid* small JPEG (not
garbage bytes) so validate_type always succeeds on the clean path --
isolating that test from validate_type's own unrelated rejection paths,
which tests/media/test_pipeline.py already covers.

Only a NO_THREATS_FOUND verdict runs ImageUploadPipeline at all. Any other
verdict (THREATS_FOUND, or an unrecognized status -- fail-closed) is
rejected directly by the handler via the existing State machine plus a
DeleteObject, and must never call GetObject: the quarantine bucket policy
denies GetObject to every principal except GuardDuty's role until an
object is tagged NO_THREATS_FOUND, so validate_type's GetObject would
otherwise raise an unhandled ClientError instead of ever reaching
Rejected. See app.media.lambda_handler's own module docstring.
"""

from __future__ import annotations

import io
import json
import threading
import time
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import boto3
import pytest
from moto import mock_aws
from PIL import Image
from sqlalchemy import text

import app.dependencies as app_dependencies
from app.db import Base, make_engine, make_session_factory
from app.dependencies import get_settings
from app.media.models import Media, MediaStatus
from app.users.models import User
from tests.clear_tables import clear_tables

FIXTURES = Path(__file__).parent.parent / "fixtures"
QUARANTINE_BUCKET = "fanwire-media-quarantine"
PUBLIC_BUCKET = "fanwire-media-public"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text())


def _jpeg_bytes() -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10), (255, 0, 0)).save(buffer, format="JPEG")
    return buffer.getvalue()


@pytest.fixture()
def session_factory(postgres_url):
    engine = make_engine(postgres_url)
    Base.metadata.create_all(engine)
    yield make_session_factory(engine)
    clear_tables(engine)
    engine.dispose()


@pytest.fixture(autouse=True)
def _wire_env_and_caches(monkeypatch, postgres_url):
    monkeypatch.setenv("DATABASE_URL", postgres_url)
    monkeypatch.setenv("AWS_DEFAULT_REGION", "us-east-1")
    monkeypatch.delenv("AWS_ENDPOINT_URL", raising=False)
    get_settings.cache_clear()
    app_dependencies._get_session_factory.cache_clear()
    import app.media.dependencies as media_dependencies

    media_dependencies.get_s3_client.cache_clear()
    yield
    get_settings.cache_clear()
    app_dependencies._get_session_factory.cache_clear()
    media_dependencies.get_s3_client.cache_clear()


@pytest.fixture()
def s3_and_media(session_factory):
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=QUARANTINE_BUCKET)
        client.create_bucket(Bucket=PUBLIC_BUCKET)

        with session_factory() as session:
            uploader = User(
                cognito_sub="sub-media-handler",
                username="media_handler_user",
                date_of_birth=date(1990, 1, 1),
            )
            session.add(uploader)
            session.commit()

            media_by_key = {}
            for key in (
                "uploads/42/original.jpg",
                "uploads/43/original.jpg",
                "uploads/44/original.jpg",
            ):
                media = Media(
                    uploader_id=uploader.id,
                    status=MediaStatus.UPLOADED,
                    s3_key_quarantine=key,
                )
                session.add(media)
                session.commit()
                client.put_object(Bucket=QUARANTINE_BUCKET, Key=key, Body=_jpeg_bytes())
                media_by_key[key] = media.id

        yield client, media_by_key


class _S3GetObjectSpy:
    """Delegates every S3 call to a real (moto-backed) client, but records
    every get_object call so a test can assert it was never made -- proving
    the handler never attempts to read a quarantine object the bucket
    policy would deny GetObject on for a non-clean scan result (see
    app.media.lambda_handler's module docstring)."""

    def __init__(self, real_client) -> None:
        self._real = real_client
        self.get_object_calls: list[dict] = []

    def get_object(self, **kwargs):
        self.get_object_calls.append(kwargs)
        return self._real.get_object(**kwargs)

    def __getattr__(self, name):
        return getattr(self._real, name)


def _spy_on_get_s3_client(monkeypatch, spy) -> None:
    import app.media.lambda_handler as media_lambda_handler

    monkeypatch.setattr(media_lambda_handler, "get_s3_client", lambda: spy)


def test_clean_scan_result_processes_media_to_processed(session_factory, s3_and_media):
    from app.media.lambda_handler import handler

    _, media_by_key = s3_and_media
    event = _load_fixture("media_scan_result_clean_sqs_event.json")

    result = handler(event, None)

    assert result == {"batchItemFailures": []}
    with session_factory() as session:
        media = session.get(Media, media_by_key["uploads/42/original.jpg"])
        assert media.status == MediaStatus.PROCESSED
        assert media.s3_key_quarantine is None
        assert media.s3_key_public is not None


def test_multiframe_scan_rejection_is_terminal_across_duplicate_deliveries(
    session_factory, s3_and_media, monkeypatch
):
    from app.media.lambda_handler import handler

    client, media_by_key = s3_and_media
    key = "uploads/42/original.jpg"
    buffer = io.BytesIO()
    Image.new("RGB", (12, 12), "red").save(
        buffer, format="PNG", save_all=True, append_images=[Image.new("RGB", (12, 12), "blue")]
    )
    client.put_object(Bucket=QUARANTINE_BUCKET, Key=key, Body=buffer.getvalue())
    spy = _S3GetObjectSpy(client)
    _spy_on_get_s3_client(monkeypatch, spy)
    event = _load_fixture("media_scan_result_clean_sqs_event.json")

    for _ in range(2):
        assert handler(event, None) == {"batchItemFailures": []}
    assert len(spy.get_object_calls) == 1
    with session_factory() as session:
        media = session.get(Media, media_by_key[key])
        assert media.status == MediaStatus.REJECTED
        assert media.s3_key_quarantine is None
        assert media.s3_key_public is None
        assert media.s3_key_thumbnail is None
    assert client.list_objects_v2(Bucket=QUARANTINE_BUCKET, Prefix=key)["KeyCount"] == 0
    assert client.list_objects_v2(Bucket=PUBLIC_BUCKET)["KeyCount"] == 0



def test_threats_found_scan_result_rejects_and_deletes_the_object_without_get_object(
    session_factory, s3_and_media, monkeypatch
):
    # THREATS_FOUND objects stay GetObject-denied by the quarantine bucket
    # policy (only a NO_THREATS_FOUND tag unlocks read) -- the handler must
    # reject via the State machine + DeleteObject directly, never by running
    # ImageUploadPipeline (whose validate_type step opens with GetObject).
    from botocore.exceptions import ClientError

    from app.media.lambda_handler import handler

    s3_client, media_by_key = s3_and_media
    spy = _S3GetObjectSpy(s3_client)
    _spy_on_get_s3_client(monkeypatch, spy)
    event = _load_fixture("media_scan_result_threats_found_sqs_event.json")

    result = handler(event, None)

    assert result == {"batchItemFailures": []}
    assert spy.get_object_calls == []
    with session_factory() as session:
        media = session.get(Media, media_by_key["uploads/43/original.jpg"])
        assert media.status == MediaStatus.REJECTED
        assert media.s3_key_quarantine is None
        assert media.s3_key_public is None
    with pytest.raises(ClientError):
        s3_client.head_object(Bucket=QUARANTINE_BUCKET, Key="uploads/43/original.jpg")


def test_unknown_scan_status_fails_closed_to_rejected_without_get_object(
    session_factory, s3_and_media, monkeypatch
):
    # The contract's required fail-closed test: an unrecognized
    # scanResultStatus (here "UNSUPPORTED") must never leave Media Processed,
    # and -- same reasoning as THREATS_FOUND above -- must never call
    # GetObject on an object GuardDuty didn't tag NO_THREATS_FOUND.
    from botocore.exceptions import ClientError

    from app.media.lambda_handler import handler

    s3_client, media_by_key = s3_and_media
    spy = _S3GetObjectSpy(s3_client)
    _spy_on_get_s3_client(monkeypatch, spy)
    event = _load_fixture("media_scan_result_unknown_status_sqs_event.json")

    result = handler(event, None)

    assert result == {"batchItemFailures": []}
    assert spy.get_object_calls == []
    with session_factory() as session:
        media = session.get(Media, media_by_key["uploads/44/original.jpg"])
        assert media.status == MediaStatus.REJECTED
        assert media.status != MediaStatus.PROCESSED
        assert media.s3_key_quarantine is None
    with pytest.raises(ClientError):
        s3_client.head_object(Bucket=QUARANTINE_BUCKET, Key="uploads/44/original.jpg")


def test_no_matching_media_row_is_a_no_op_not_a_batch_item_failure(session_factory, s3_and_media):
    # Duplicate/late SQS delivery for an object already finalized
    # (s3_key_quarantine cleared once Processed/Rejected) -- must not be
    # treated as a failure requiring redelivery.
    from app.media.lambda_handler import handler

    event = _load_fixture("media_scan_result_clean_sqs_event.json")
    body = json.loads(event["Records"][0]["body"])
    body["detail"]["s3ObjectDetails"]["objectKey"] = "uploads/999/original.jpg"
    event["Records"][0]["body"] = json.dumps(body)

    result = handler(event, None)

    assert result == {"batchItemFailures": []}


def test_concurrent_duplicate_clean_scan_publishes_once_without_retry(
    session_factory, s3_and_media, monkeypatch
):
    """A duplicate that read the row before the first commit must recheck the
    locked row after waiting, then finish as a successful no-op."""
    from concurrent.futures import ThreadPoolExecutor

    from app.media import lambda_handler
    from app.media.pipeline import ImageUploadPipeline

    client, media_by_key = s3_and_media
    key = "uploads/42/original.jpg"
    event = _load_fixture("media_scan_result_clean_sqs_event.json")
    backend_ids: dict[int, int] = {}
    backend_ids_lock = threading.Lock()
    second_session_opened = threading.Event()
    first_get_object = threading.Event()
    release_get_object = threading.Event()
    s3_calls = {"gets": 0, "puts": 0, "deletes": 0}
    s3_lock = threading.Lock()
    pipeline_runs = 0
    pipeline_lock = threading.Lock()
    session_sequence = 0

    class _BlockingS3:
        def get_object(self, **kwargs):
            with s3_lock:
                s3_calls["gets"] += 1
                is_first = s3_calls["gets"] == 1
            if is_first:
                first_get_object.set()
                assert release_get_object.wait(15), "first S3 read was never released"
            return client.get_object(**kwargs)

        def put_object(self, **kwargs):
            with s3_lock:
                s3_calls["puts"] += 1
            return client.put_object(**kwargs)

        def delete_object(self, **kwargs):
            with s3_lock:
                s3_calls["deletes"] += 1
            return client.delete_object(**kwargs)

    class _CountingPipeline(ImageUploadPipeline):
        def run(self):
            nonlocal pipeline_runs
            with pipeline_lock:
                pipeline_runs += 1
            return super().run()

    engine = session_factory.kw["bind"]

    def open_worker_session():
        nonlocal session_sequence
        session = session_factory()
        backend_id = session.execute(text("SELECT pg_backend_pid()")).scalar_one()
        with backend_ids_lock:
            session_sequence += 1
            backend_ids[session_sequence] = backend_id
            if session_sequence == 2:
                second_session_opened.set()
        return session

    monkeypatch.setattr(lambda_handler, "open_session", open_worker_session)
    monkeypatch.setattr(
        lambda_handler,
        "get_settings",
        lambda: SimpleNamespace(
            media_quarantine_bucket=QUARANTINE_BUCKET,
            media_public_bucket=PUBLIC_BUCKET,
        ),
    )
    monkeypatch.setattr(lambda_handler, "get_s3_client", lambda: _BlockingS3())
    monkeypatch.setattr(lambda_handler, "ImageUploadPipeline", _CountingPipeline)

    def deliver():
        return lambda_handler.handler(event, None)

    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(deliver)
        try:
            assert first_get_object.wait(15), "first delivery did not enter the image pipeline"
            second = workers.submit(deliver)
            assert second_session_opened.wait(15), "second delivery did not open its database session"

            deadline = time.monotonic() + 15
            while time.monotonic() < deadline:
                with engine.connect() as connection:
                    blockers = connection.execute(
                        text("SELECT pg_blocking_pids(:pid)"), {"pid": backend_ids[2]}
                    ).scalar_one()
                if backend_ids[1] in blockers:
                    break
                assert not second.done(), "duplicate did not wait behind the first row lock"
                time.sleep(0.01)
            else:
                pytest.fail("second delivery never waited on the locked media row")
        finally:
            release_get_object.set()

        assert first.result(timeout=20) == {"batchItemFailures": []}
        assert second.result(timeout=20) == {"batchItemFailures": []}

    assert pipeline_runs == 1
    assert s3_calls == {"gets": 1, "puts": 2, "deletes": 1}
    with session_factory() as session:
        media = session.get(Media, media_by_key[key])
        assert media.status == MediaStatus.PROCESSED
        assert media.s3_key_quarantine is None
        assert media.s3_key_public is not None
    assert client.list_objects_v2(Bucket=PUBLIC_BUCKET)["KeyCount"] == 2
