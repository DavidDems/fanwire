"""predictions/ FastAPI dependencies: the feature switch and the pick limiter.

get_pick_rate_limiter (PREDICTIONS-003) wires PUT /predictions/picks' per-user
limit, the real app.predictions.rate_limit.PickCountRateLimiter, on the
request's session with its limit from Settings (pick_rate_limit_per_hour), as
app.media.dependencies.get_upload_rate_limiter does. Route tests override it
with FakePickRateLimiter.
"""

from __future__ import annotations

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.dependencies import get_session, get_settings
from app.predictions.rate_limit import PickCountRateLimiter, PickRateLimiter
from app.settings import Settings


def require_predictions_enabled(settings: Settings = Depends(get_settings)) -> None:
    """The PREDICTIONS_ENABLED switch, the router's one dependency.

    Off, every predictions route answers exactly what an unknown path answers
    (404 "Not Found"), before auth, body validation or any session.
    """
    if not settings.predictions_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")


def get_pick_rate_limiter(
    session: Session = Depends(get_session),
    settings: Settings = Depends(get_settings),
) -> PickRateLimiter:
    return PickCountRateLimiter(session, per_hour=settings.pick_rate_limit_per_hour)
