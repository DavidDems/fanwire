"""predictions/ FastAPI dependencies."""

from __future__ import annotations

from fastapi import Depends, HTTPException, status

from app.dependencies import get_settings
from app.settings import Settings


def require_predictions_enabled(settings: Settings = Depends(get_settings)) -> None:
    """The PREDICTIONS_ENABLED switch, the router's one dependency.

    Off, every predictions route answers exactly what an unknown path answers
    (404 "Not Found"), before auth, body validation or any session.
    """
    if not settings.predictions_enabled:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
