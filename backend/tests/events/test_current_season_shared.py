"""`current_season` lives in app.events.dataset (EVENTS-020): the results
scraper needs it without importing refresh_handler, which pulls in
kagglehub, boto3 and the models. A move, not a copy: refresh_handler
re-exports the same function."""

from __future__ import annotations

from datetime import date

import pytest

from app.events import dataset, refresh_handler


def test_refresh_handler_reexports_datasets_current_season() -> None:
    assert dataset.current_season is refresh_handler.current_season
    assert "current_season" in refresh_handler.__all__


@pytest.mark.parametrize(
    ("today", "season"),
    [
        (date(2026, 9, 30), "2025-26"),
        (date(2026, 10, 1), "2026-27"),
        (date(2027, 1, 16), "2026-27"),
        (date(2027, 11, 6), "2027-28"),
        (date(2099, 12, 31), "2099-00"),
    ],
)
def test_current_season_from_dataset(today: date, season: str) -> None:
    assert dataset.current_season(today) == season
