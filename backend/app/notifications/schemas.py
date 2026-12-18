"""Pydantic request/response models for notifications/ routes.

`NotificationOut.model_config = ConfigDict(from_attributes=True)` lets it
build directly from app.notifications.models.Notification ORM instances,
same pattern as app.posts.schemas.PostOut / app.users.schemas.UserOut.
Its `picks` is built from the Notification.picks property: the counts of a
picks_settled row, null on every other type (the frontend writes the words).

NotificationPreferenceOut/UpdateNotificationPreferenceRequest are built by
hand from plain values in app.notifications.routes (not from_attributes),
since GET /notifications/preference must return a default value even when
no NotificationPreference row exists yet. email_available is response only:
it is derived from Settings on every answer, and the request model ignores it.
"""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.notifications.models import NotificationType


class PicksSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    won: int
    lost: int
    voided: int
    points: int
    void_nba_game_id: int | None


class NotificationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    recipient_user_id: int
    type: NotificationType
    actor_user_id: int
    reference_id: int | None
    picks: PicksSummaryOut | None = None
    picks_day: date | None = None
    created_at: datetime


class NotificationPreferenceOut(BaseModel):
    email_notifications_enabled: bool
    email_available: bool


class UpdateNotificationPreferenceRequest(BaseModel):
    email_notifications_enabled: bool
