import os
import tomllib
from pathlib import Path

from app.startup_gc import collector_paused

with collector_paused():
    from fastapi import FastAPI
    from mangum import Mangum

    from app.cold_start import warm_up_if_lambda
    from app.events.routes import router as events_router
    from app.feed.routes import router as feed_router
    from app.media.routes import router as media_router
    from app.notifications.routes import router as notifications_router
    from app.perf_tracing import telemetry_config
    from app.posts.routes import router as posts_router
    from app.predictions.routes import router as predictions_router
    from app.ratings.routes import router as ratings_router
    from app.request_log import RequestLog
    from app.search.routes import router as search_router
    from app.users.routes import router as users_router

# Fanwire configures no OpenTelemetry (Lambda logs and Powertools are its
# observability), so FastAPI's native instrumentation is switched off rather
# than left to guess from the global providers: opentelemetry-api 1.46.0 made
# that guess wrong and every request fail (tests/test_main_telemetry.py).
# Only a local performance run turns tracing on (app.perf_tracing).
#
# The API docs and the schema document exist only on the dev server: without
# `openapi_url` FastAPI serves neither. Read from the environment itself, because
# Settings does not exist yet. scripts/export_openapi.py needs no route.
app = FastAPI(
    title="fanwire",
    openapi_url="/openapi.json" if os.environ.get("ENVIRONMENT") == "development" else None,
    telemetry=telemetry_config(),
)

app.add_middleware(RequestLog)

app.include_router(events_router)
app.include_router(users_router)
app.include_router(media_router)
app.include_router(posts_router)
app.include_router(notifications_router)
app.include_router(feed_router)
app.include_router(search_router)
app.include_router(predictions_router)
app.include_router(ratings_router)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


_PYPROJECT_PATH = Path(__file__).resolve().parent.parent / "pyproject.toml"


def _backend_version() -> str:
    with _PYPROJECT_PATH.open("rb") as f:
        data = tomllib.load(f)
    version = data["project"]["version"]
    assert isinstance(version, str)
    return version


@app.get("/health/version")
def health_version() -> dict[str, str]:
    return {"version": _backend_version()}


handler = Mangum(app)

# Build the per-container pieces during Lambda's init phase, not inside the
# first request (INFRA-014, app.cold_start).
warm_up_if_lambda(handler)
