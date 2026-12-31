"""FastAPI dependency wiring for posts/'s write path — the pre-publish
moderation chain, PublishPostFacade and the report rate limiter.

Per AGENTS.md's connection rule, this module imports from app.posts.*,
app.eventbus and app.dependencies, plus
app.users.service.account_created_at, the users module's public read of an
account's creation time (HeuristicSpamScorer takes it as an injected
callable, bound here to the request's session, so app.posts.moderation
itself never imports app.users).

The chain holds no fake: SpamScoreCheck is wired against the real
HeuristicSpamScorer (POSTS-003), its threshold and new-account age from
Settings (spam_score_threshold / spam_new_account_hours), and
RateLimitCheck against the real PostCountRateLimiter (POSTS-002), its
limits from Settings (post_rate_limit_per_minute /
post_rate_limit_per_hour). FakeSpamScorer and FakeRateLimiter are test
doubles only. ProfanityFilter is config-driven via Settings; the spam
scorer's account age, RateLimitCheck and DuplicateContentCheck are
DB-backed.

get_report_rate_limiter (POSTS-010) wires POST /posts/{post_id}/report's
limit, the real ReportCountRateLimiter, its limits from Settings
(report_rate_limit_per_minute / report_rate_limit_per_hour). Route tests
override it with FakeRateLimiter.

get_post_media_remover (ADR 0063) is what DELETE /posts/{post_id} calls once
the post is hidden: media/'s remove_deleted_post_media, bound to the request's
session and the two buckets.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from aws_lambda_powertools import Logger
from fastapi import Depends
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.dependencies import get_event_bus, get_session, get_settings
from app.eventbus import PostEventBus
from app.media.dependencies import get_removal_s3_client
from app.media.service import remove_deleted_post_media
from app.posts.facade import PublishPostFacade
from app.posts.moderation import (
    DuplicateContentCheck,
    HeuristicSpamScorer,
    ModerationCheck,
    PostCountRateLimiter,
    ProfanityFilter,
    RateLimitCheck,
    RateLimiter,
    ReportCountRateLimiter,
    SpamScoreCheck,
)
from app.settings import Settings
from app.users.service import account_created_at

logger = Logger()


def get_moderation_chain(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> ModerationCheck:
    """Assembles the fixed-order chain ProfanityFilter -> SpamScoreCheck ->
    RateLimitCheck -> DuplicateContentCheck (per app.posts.moderation's own
    docstring -- don't rearrange)."""
    banned_words = frozenset(
        word.strip().lower()
        for word in settings.moderation_banned_words.split(",")
        if word.strip()
    )

    profanity = ProfanityFilter(banned_words)
    spam = SpamScoreCheck(
        HeuristicSpamScorer(
            account_created_at=lambda user_id: account_created_at(session, user_id),
            now=lambda: datetime.now(UTC),
            new_account_age=timedelta(hours=settings.spam_new_account_hours),
        ),
        settings.spam_score_threshold,
    )
    rate_limit = RateLimitCheck(
        PostCountRateLimiter(
            session,
            per_minute=settings.post_rate_limit_per_minute,
            per_hour=settings.post_rate_limit_per_hour,
        )
    )
    duplicate = DuplicateContentCheck(session)

    profanity.set_next(spam).set_next(rate_limit).set_next(duplicate)
    return profanity


def get_publish_post_facade(
    session: Session = Depends(get_session),
    moderation_chain: ModerationCheck = Depends(get_moderation_chain),
    event_bus: PostEventBus = Depends(get_event_bus),
) -> PublishPostFacade:
    return PublishPostFacade(session, moderation_chain, event_bus)


def get_report_rate_limiter(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> RateLimiter:
    return ReportCountRateLimiter(
        session,
        per_minute=settings.report_rate_limit_per_minute,
        per_hour=settings.report_rate_limit_per_hour,
    )


def get_post_media_remover(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> Callable[[int], None]:
    """Never raises: the post is already hidden, and what this could not
    remove the scheduled job does (app.account_deletion_handler)."""

    def remove(post_id: int) -> None:
        try:
            remove_deleted_post_media(
                session,
                get_s3_client=get_removal_s3_client,
                quarantine_bucket=settings.media_quarantine_bucket,
                public_bucket=settings.media_public_bucket,
                post_id=post_id,
            )
        except SQLAlchemyError as exc:
            session.rollback()
            logger.warning("deleted post media kept", extra={"error": type(exc).__name__})

    return remove
