"""Confirms app.main actually wires in every module's router — the gap
this whole Phase 2a unit closes (per wiki/GeneralContext/Prompts/
phase-2-manager-agent.md: "events/, users/, media/, and posts/ each have
real FastAPI routes wired into app.main, and GET /openapi.json ... reflects
all of them"). Written before app.main includes any router.

Checks the live OpenAPI schema (FastAPI's own auto-generated
/openapi.json) rather than re-asserting each route's own behavior --
that's each module's own test_routes.py's job. This test only proves the
routers are actually registered on the one shared `app` instance, not
just importable/working in isolation.
"""

from fastapi.testclient import TestClient

from app.main import app


def test_openapi_schema_includes_events_routes():
    client = TestClient(app)
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]

    assert "/events/teams" in paths
    assert "/events/teams/{team_id}" in paths
    assert "/events/games" in paths
    assert "/events/games/{game_id}" in paths


def test_openapi_schema_includes_users_routes():
    client = TestClient(app)
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]

    assert "/users" in paths
    assert "/users/{user_id}" in paths
    assert "/users/me" in paths
    assert "/users/{user_id}/follow" in paths


def test_openapi_schema_includes_media_routes():
    client = TestClient(app)
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]

    assert "/media/uploads" in paths
    assert "/media/{media_id}" in paths


def test_openapi_schema_includes_posts_routes():
    client = TestClient(app)
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]

    assert "/posts" in paths
    assert "/posts/{post_id}" in paths
    assert "/posts/{post_id}/replies" in paths
    assert "/posts/{post_id}/like" in paths
    assert "/posts/{post_id}/report" in paths


def test_openapi_schema_includes_the_repost_toggle_routes():
    """POSTS-001: POST and DELETE /posts/{post_id}/repost."""
    client = TestClient(app)
    paths = client.get("/openapi.json").json()["paths"]

    assert "/posts/{post_id}/repost" in paths
    assert {"post", "delete"} <= set(paths["/posts/{post_id}/repost"])


def test_openapi_post_view_carries_the_counters_and_the_reposted_post():
    """POSTS-001: reply_count, repost_count, reposted_by_viewer and
    reposted_post on PostView."""
    client = TestClient(app)
    post_view = client.get("/openapi.json").json()["components"]["schemas"]["PostView"]

    assert {"reply_count", "repost_count", "reposted_by_viewer", "reposted_post"} <= set(
        post_view["properties"]
    )
    assert {"reply_count", "repost_count", "reposted_by_viewer"} <= set(post_view["required"])


def test_openapi_schema_includes_feed_routes():
    client = TestClient(app)
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]

    assert "/feed" in paths
    assert "/feed/thread/{post_id}" in paths
    assert "/feed/user/{user_id}" in paths


def test_openapi_get_feed_answers_home_feed_page_through_a_cursor():
    """FEED-004 (ADR 0056): GET /feed takes `cursor` and `limit` (default 4,
    1 to 50) and answers HomeFeedPage; GET /feed/user/{user_id} keeps
    FeedPage and before_id. The frontend's generated types read this."""
    schema = TestClient(app).get("/openapi.json").json()
    feed = schema["paths"]["/feed"]["get"]
    params = {param["name"]: param for param in feed["parameters"]}

    assert set(params) == {"cursor", "limit"}
    assert params["limit"]["schema"]["default"] == 4
    assert params["limit"]["schema"]["minimum"] == 1
    assert params["limit"]["schema"]["maximum"] == 50
    ok = feed["responses"]["200"]["content"]["application/json"]["schema"]
    assert ok == {"$ref": "#/components/schemas/HomeFeedPage"}

    page = schema["components"]["schemas"]["HomeFeedPage"]
    assert set(page["properties"]) == {"items", "next_cursor", "end", "reset"}
    assert set(page["required"]) == {"items", "next_cursor", "end", "reset"}
    end_values = {
        value
        for variant in page["properties"]["end"].get("anyOf", [page["properties"]["end"]])
        for value in variant.get("enum", [])
    }
    assert end_values == {"exhausted", "capped"}

    user_feed = schema["paths"]["/feed/user/{user_id}"]["get"]
    user_ok = user_feed["responses"]["200"]["content"]["application/json"]["schema"]
    assert user_ok == {"$ref": "#/components/schemas/FeedPage"}
    assert "before_id" in {param["name"] for param in user_feed["parameters"]}


def test_openapi_schema_includes_search_routes():
    client = TestClient(app)
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]

    assert "/search/accounts" in paths
    assert "/search/posts" in paths
    assert "/search/games" in paths
    assert "/search/games/filters" in paths


def test_health_check_still_works_alongside_the_new_routers():
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_openapi_schema_documents_429_on_the_post_creating_routes():
    """POSTS-002: both routes that publish a post answer 429 when the
    author's rate limit refuses it, and the contract says so."""
    client = TestClient(app)
    paths = client.get("/openapi.json").json()["paths"]

    assert "429" in paths["/posts"]["post"]["responses"]
    assert "429" in paths["/posts/{post_id}/repost"]["post"]["responses"]


def test_openapi_schema_includes_predictions_routes():
    """PREDICTIONS-001: the predictions router is mounted, flag or no flag."""
    client = TestClient(app)
    paths = client.get("/openapi.json").json()["paths"]

    assert "/predictions/games" in paths
    assert "/predictions/picks/{nba_game_id}" in paths
    assert "/predictions/leaderboards" in paths
