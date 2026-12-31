"""Scheduled bounded scan; accepted work progresses even after flag rollback.

It also deletes what is left of deleted posts' images (ADR 0063): those whose
delete could not reach storage, and those deleted before images went at once.
"""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.account_deletion import get_cognito_client, get_s3_client, reconcile_account_deletions
from app.db import make_engine, make_session_factory
from app.dependencies import get_settings
from app.media.service import remove_deleted_post_media

#: Two storage calls of at most 12 seconds each, and time to record the result.
_MEDIA_RESERVE_MS = 30000


def handler(event: dict[str, Any], context: Any) -> dict[str, int]:
    if context.get_remaining_time_in_millis() < 10000:
        return {"examined": 0, "completed": 0, "retrying": 0}
    settings = get_settings()
    engine = make_engine(settings.database_url)
    try:
        factory, s3_client = make_session_factory(engine), get_s3_client()
        summary = reconcile_account_deletions(factory, settings=settings,
            s3_client=s3_client, cognito_client=get_cognito_client(), now=datetime.now(UTC),
            batch_size=10, max_objects=1000,
            remaining_time_ms=context.get_remaining_time_in_millis)
        media_removed = True
        if context.get_remaining_time_in_millis() >= _MEDIA_RESERVE_MS:
            with factory() as session:
                media_removed = remove_deleted_post_media(session, get_s3_client=lambda: s3_client,
                    quarantine_bucket=settings.media_quarantine_bucket,
                    public_bucket=settings.media_public_bucket)
        if summary["retrying"]:
            raise RuntimeError("Account deletion work requires retry")
        if not media_removed:
            raise RuntimeError("Deleted post images require retry")
        return summary
    finally:
        engine.dispose()
