"""PREDICTIONS-001: the predictions API contract, read from app.openapi().

The contract is fixed before any behaviour exists (ADR 0037): the frontend
generates its types from this schema, so every path, operation, parameter,
component name and field is pinned here. The routes stay in the schema
whatever PREDICTIONS_ENABLED says; the switch only changes what they answer
(tests/predictions/test_switch.py). FRONTEND-080 added the ninth operation,
GET /predictions/seasons/{season}/ratings (SeasonRatingsOut, TeamRatingOut).
"""

from __future__ import annotations

from typing import Any

import pytest

from app.main import app

_PREFIX = "/predictions"

_OPERATIONS = {
    ("get", "/predictions/games"),
    ("get", "/predictions/games/{nba_game_id}"),
    ("put", "/predictions/picks/{nba_game_id}"),
    ("delete", "/predictions/picks/{nba_game_id}"),
    ("get", "/predictions/me/picks"),
    ("get", "/predictions/users/{user_id}/record"),
    ("get", "/predictions/leaderboards"),
    ("get", "/predictions/model"),
    ("get", "/predictions/seasons/{season}/ratings"),
}

_NEW_SCHEMAS = (
    "PickIn",
    "PickOut",
    "OurPredictionOut",
    "PickPointsOut",
    "CommunitySplitOut",
    "PredictionGameOut",
    "PredictionGamesOut",
    "MyPickOut",
    "MyPicksOut",
    "VsModelOut",
    "PickRecordOut",
    "PredictionBoardUserOut",
    "PredictionBoardEntryOut",
    "PredictionBoardMeOut",
    "PredictionModelRowOut",
    "PredictionBoardOut",
    "CalibrationBinOut",
    "BacktestOut",
    "LiveRecordOut",
    "SeasonRecordOut",
    "PredictionModelOut",
    "SeasonRatingsOut",
    "TeamRatingOut",
)

_SEASON_PATTERN = r"^\d{4}-\d{2}$"


# --------------------------------------------------------------------- helpers


@pytest.fixture(scope="module")
def schema() -> dict[str, Any]:
    return app.openapi()


@pytest.fixture(scope="module")
def components(schema) -> dict[str, Any]:
    return schema["components"]["schemas"]


def _ref_name(ref: str) -> str:
    return ref.rsplit("/", 1)[-1]


def _resolve(node: dict[str, Any], components: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in node:
        node = components[_ref_name(node["$ref"])]
    return node


def _variants(node: dict[str, Any], components: dict[str, Any]) -> list[dict[str, Any]]:
    """Every alternative a schema node allows, refs resolved, anyOf/allOf flattened."""
    node = _resolve(node, components)
    for key in ("anyOf", "oneOf", "allOf"):
        if key in node:
            found: list[dict[str, Any]] = []
            for sub in node[key]:
                found.extend(_variants(sub, components))
            return found
    return [node]


def _non_null(node, components) -> list[dict[str, Any]]:
    return [v for v in _variants(node, components) if v.get("type") != "null"]


def _nullable(node, components) -> bool:
    return any(v.get("type") == "null" for v in _variants(node, components))


def _types(node, components) -> set[str]:
    return {v.get("type") for v in _non_null(node, components)}


def _enum(node, components) -> set[Any]:
    values: set[Any] = set()
    for v in _non_null(node, components):
        if "enum" in v:
            values.update(v["enum"])
        elif "const" in v:
            values.add(v["const"])
    return values


def _formats(node, components) -> set[str | None]:
    return {v.get("format") for v in _non_null(node, components)}


def _refs(node: dict[str, Any]) -> set[str]:
    """Component names a node points at directly (not resolved, null ignored)."""
    if "$ref" in node:
        return {_ref_name(node["$ref"])}
    names: set[str] = set()
    for key in ("anyOf", "oneOf", "allOf"):
        for sub in node.get(key, []):
            names |= _refs(sub)
    return names


def _array_item_refs(node, components) -> set[str]:
    arrays = [v for v in _non_null(node, components) if v.get("type") == "array"]
    assert arrays, f"not an array: {node}"
    names: set[str] = set()
    for array in arrays:
        names |= _refs(array["items"])
    return names


def _component(components, name) -> dict[str, Any]:
    assert name in components, f"component schema {name} missing from app.openapi()"
    return components[name]


def _props(components, name) -> dict[str, Any]:
    return _component(components, name)["properties"]


def _operation(schema, method, path) -> dict[str, Any]:
    paths = schema["paths"]
    assert path in paths, f"{path} missing from app.openapi()"
    assert method in paths[path], f"{method.upper()} {path} missing from app.openapi()"
    return paths[path][method]


def _param(schema, method, path, name) -> dict[str, Any]:
    params = {p["name"]: p for p in _operation(schema, method, path).get("parameters", [])}
    assert name in params, f"{method.upper()} {path} has no parameter {name}: {sorted(params)}"
    return params[name]


def _response_ref(schema, method, path, status) -> set[str]:
    response = _operation(schema, method, path)["responses"][status]
    return _refs(response["content"]["application/json"]["schema"])


# --------------------------------------------------------------- paths and tags


def test_openapi_lists_exactly_the_nine_predictions_operations(schema):
    found = {
        (method, path)
        for path, item in schema["paths"].items()
        if path.startswith(_PREFIX)
        for method in item
        if method in {"get", "put", "post", "patch", "delete"}
    }
    assert found == _OPERATIONS


@pytest.mark.parametrize(("method", "path"), sorted(_OPERATIONS))
def test_every_predictions_operation_is_tagged_predictions(schema, method, path):
    assert _operation(schema, method, path)["tags"] == ["predictions"]


@pytest.mark.parametrize(
    ("method", "path", "name"),
    [
        ("get", "/predictions/games/{nba_game_id}", "nba_game_id"),
        ("put", "/predictions/picks/{nba_game_id}", "nba_game_id"),
        ("delete", "/predictions/picks/{nba_game_id}", "nba_game_id"),
        ("get", "/predictions/users/{user_id}/record", "user_id"),
    ],
)
def test_path_parameters_are_integers(schema, components, method, path, name):
    param = _param(schema, method, path, name)
    assert param["in"] == "path"
    assert _types(param["schema"], components) == {"integer"}


# ------------------------------------------------------------ query parameters


def test_games_query_parameters(schema, components):
    path = "/predictions/games"
    season = _param(schema, "get", path, "season")
    assert season["required"] is True
    assert _types(season["schema"], components) == {"string"}
    assert {v.get("pattern") for v in _non_null(season["schema"], components)} == {_SEASON_PATTERN}

    for name in ("date_from", "date_to"):
        param = _param(schema, "get", path, name)
        assert param.get("required", False) is False
        assert _types(param["schema"], components) == {"string"}
        assert _formats(param["schema"], components) == {"date"}

    team_id = _param(schema, "get", path, "team_id")
    assert team_id.get("required", False) is False
    assert _types(team_id["schema"], components) == {"integer"}


def test_ratings_season_is_a_path_parameter_with_the_season_pattern(schema, components):
    season = _param(schema, "get", "/predictions/seasons/{season}/ratings", "season")
    assert season["in"] == "path"
    assert season["required"] is True
    assert _types(season["schema"], components) == {"string"}
    assert {v.get("pattern") for v in _non_null(season["schema"], components)} == {_SEASON_PATTERN}


def test_my_picks_query_parameters(schema, components):
    path = "/predictions/me/picks"
    season = _param(schema, "get", path, "season")
    assert season.get("required", False) is False
    assert {v.get("pattern") for v in _non_null(season["schema"], components)} == {_SEASON_PATTERN}

    state = _param(schema, "get", path, "state")
    assert state.get("required", False) is False
    assert _enum(state["schema"], components) == {"open", "settled"}

    before_id = _param(schema, "get", path, "before_id")
    assert before_id.get("required", False) is False
    variants = _non_null(before_id["schema"], components)
    assert {v.get("type") for v in variants} == {"integer"}
    assert all(v.get("minimum") == 1 or v.get("exclusiveMinimum") == 0 for v in variants), variants


def test_record_query_parameters(schema, components):
    season = _param(schema, "get", "/predictions/users/{user_id}/record", "season")
    assert season.get("required", False) is False
    assert _types(season["schema"], components) == {"string"}


def test_leaderboards_query_parameters(schema, components):
    path = "/predictions/leaderboards"
    board = _param(schema, "get", path, "board")
    assert board.get("required", False) is False
    assert _enum(board["schema"], components) == {"points", "beat_model"}
    assert _resolve(board["schema"], components).get("default") == "points" or (
        board["schema"].get("default") == "points"
    )

    period = _param(schema, "get", path, "period")
    assert period["required"] is True
    assert _enum(period["schema"], components) == {"month", "season"}

    key = _param(schema, "get", path, "key")
    assert key["required"] is True
    assert _types(key["schema"], components) == {"string"}

    scope = _param(schema, "get", path, "scope")
    assert scope.get("required", False) is False
    assert _enum(scope["schema"], components) == {"global", "following"}
    assert _resolve(scope["schema"], components).get("default") == "global" or (
        scope["schema"].get("default") == "global"
    )

    before_rank = _param(schema, "get", path, "before_rank")
    assert before_rank.get("required", False) is False
    assert _types(before_rank["schema"], components) == {"string"}


# ------------------------------------------------------- responses and models


@pytest.mark.parametrize(
    ("method", "path", "model", "statuses"),
    [
        ("get", "/predictions/games", "PredictionGamesOut", {"200", "404", "422"}),
        ("get", "/predictions/games/{nba_game_id}", "PredictionGameOut", {"200", "404"}),
        ("put", "/predictions/picks/{nba_game_id}", "PickOut", {"200", "404", "409", "422", "429"}),
        ("get", "/predictions/me/picks", "MyPicksOut", {"200"}),
        ("get", "/predictions/users/{user_id}/record", "PickRecordOut", {"200", "404"}),
        ("get", "/predictions/leaderboards", "PredictionBoardOut", {"200", "401", "422"}),
        ("get", "/predictions/model", "PredictionModelOut", {"200"}),
        ("get", "/predictions/seasons/{season}/ratings", "SeasonRatingsOut", {"200", "422"}),
    ],
)
def test_response_model_and_declared_status_codes(schema, method, path, model, statuses):
    responses = _operation(schema, method, path)["responses"]
    assert statuses <= set(responses), f"{method.upper()} {path}: {sorted(responses)}"
    assert _response_ref(schema, method, path, "200") == {model}


def test_put_pick_takes_a_pick_in_body(schema):
    body = _operation(schema, "put", "/predictions/picks/{nba_game_id}")["requestBody"]
    assert body["required"] is True
    assert _refs(body["content"]["application/json"]["schema"]) == {"PickIn"}


def test_delete_pick_answers_204_with_no_body_and_declares_404_and_409(schema):
    responses = _operation(schema, "delete", "/predictions/picks/{nba_game_id}")["responses"]
    assert {"204", "404", "409"} <= set(responses)
    assert "200" not in responses
    assert "content" not in responses["204"]


# --------------------------------------------------------- component schemas


def test_every_new_component_schema_exists(components):
    missing = [name for name in _NEW_SCHEMAS if name not in components]
    assert missing == []


def test_no_component_name_is_prefixed_with_a_module_path(components):
    prefixed = sorted(name for name in components if name.startswith("app__") or "__" in name)
    assert prefixed == []


def test_events_component_names_are_untouched(components):
    """LeaderBoardOut, RecordOut and GameOut are events'; predictions' names
    differ, so no collision makes FastAPI rename either side."""
    for name in ("LeaderBoardOut", "RecordOut", "GameOut", "TeamRefOut"):
        assert name in components
    assert not set(_NEW_SCHEMAS) & {"LeaderBoardOut", "RecordOut", "GameOut"}


def test_every_new_field_name_is_snake_case(components):
    for name in _NEW_SCHEMAS:
        for field in _props(components, name):
            assert field == field.lower() and " " not in field, f"{name}.{field}"


def _assert_fields(components, name, expected):
    assert set(_props(components, name)) == set(expected), name


def test_pick_in(components):
    _assert_fields(components, "PickIn", {"side"})
    props = _props(components, "PickIn")
    assert _component(components, "PickIn")["required"] == ["side"]
    assert _enum(props["side"], components) == {"home", "away"}


def test_pick_out(components):
    _assert_fields(
        components,
        "PickOut",
        {
            "id",
            "nba_game_id",
            "season",
            "game_date",
            "side",
            "picked_team_id",
            "points_if_correct",
            "model_prob",
            "status",
            "created_at",
            "updated_at",
            "settled_at",
        },
    )
    p = _props(components, "PickOut")
    assert _types(p["id"], components) == {"integer"}
    assert _types(p["nba_game_id"], components) == {"integer"}
    assert _types(p["season"], components) == {"string"}
    assert _formats(p["game_date"], components) == {"date"}
    assert _enum(p["side"], components) == {"home", "away"}
    assert _types(p["points_if_correct"], components) == {"integer"}
    assert _types(p["model_prob"], components) == {"number"}
    assert _nullable(p["model_prob"], components)
    assert _enum(p["status"], components) == {"open", "won", "lost", "void"}
    assert _formats(p["created_at"], components) == {"date-time"}
    assert _formats(p["updated_at"], components) == {"date-time"}
    assert _formats(p["settled_at"], components) == {"date-time"}
    assert _nullable(p["settled_at"], components)


def test_our_prediction_out(components):
    _assert_fields(
        components,
        "OurPredictionOut",
        {"model_key", "home_win_prob", "expected_margin", "computed_at"},
    )
    p = _props(components, "OurPredictionOut")
    assert _types(p["home_win_prob"], components) == {"number"}
    assert _types(p["expected_margin"], components) == {"number"}
    assert _formats(p["computed_at"], components) == {"date-time"}


def test_pick_points_out(components):
    _assert_fields(components, "PickPointsOut", {"home", "away"})
    p = _props(components, "PickPointsOut")
    assert _types(p["home"], components) == {"integer"}
    assert _types(p["away"], components) == {"integer"}


def test_community_split_out(components):
    _assert_fields(components, "CommunitySplitOut", {"home_share", "away_share", "picks"})
    p = _props(components, "CommunitySplitOut")
    for share in ("home_share", "away_share"):
        (variant,) = _non_null(p[share], components)
        assert variant["type"] == "number"
        assert variant.get("minimum") == 0 and variant.get("maximum") == 1, variant
    assert _types(p["picks"], components) == {"integer"}


def test_prediction_game_out(components):
    _assert_fields(
        components,
        "PredictionGameOut",
        {
            "nba_game_id",
            "season",
            "lock_at",
            "state",
            "our_prediction",
            "points_if_correct",
            "my_pick",
            "community",
        },
    )
    p = _props(components, "PredictionGameOut")
    assert _formats(p["lock_at"], components) == {"date-time"}
    assert _enum(p["state"], components) == {"open", "locked", "settled", "void"}
    assert _refs(p["our_prediction"]) == {"OurPredictionOut"}
    assert _nullable(p["our_prediction"], components)
    assert _refs(p["points_if_correct"]) == {"PickPointsOut"}
    assert not _nullable(p["points_if_correct"], components)
    assert _refs(p["my_pick"]) == {"PickOut"}
    assert _nullable(p["my_pick"], components)
    assert _refs(p["community"]) == {"CommunitySplitOut"}
    assert _nullable(p["community"], components)


def test_prediction_games_out(components):
    _assert_fields(components, "PredictionGamesOut", {"games"})
    p = _props(components, "PredictionGamesOut")
    assert _array_item_refs(p["games"], components) == {"PredictionGameOut"}


def test_my_pick_out_reuses_events_team_ref(components):
    _assert_fields(
        components,
        "MyPickOut",
        {
            "id",
            "nba_game_id",
            "season",
            "game_date",
            "lock_at",
            "side",
            "picked_team",
            "opponent",
            "points_if_correct",
            "model_prob",
            "status",
            "settled_at",
        },
    )
    p = _props(components, "MyPickOut")
    assert _formats(p["game_date"], components) == {"date"}
    assert _formats(p["lock_at"], components) == {"date-time"}
    assert _enum(p["side"], components) == {"home", "away"}
    for team in ("picked_team", "opponent"):
        assert _refs(p[team]) == {"TeamRefOut"}
        assert _nullable(p[team], components)
    assert _types(p["points_if_correct"], components) == {"integer"}
    assert _types(p["model_prob"], components) == {"number"}
    assert _nullable(p["model_prob"], components)
    assert _enum(p["status"], components) == {"open", "won", "lost", "void"}
    assert _formats(p["settled_at"], components) == {"date-time"}
    assert _nullable(p["settled_at"], components)

    # events' TeamRefOut itself, not a redefinition under another name.
    assert set(_props(components, "TeamRefOut")) == {"id", "name", "abbreviation"}
    assert [name for name in components if "TeamRef" in name and name != "TeamRefView"] == [
        "TeamRefOut"
    ]


def test_my_picks_out(components):
    _assert_fields(components, "MyPicksOut", {"picks", "next_before_id"})
    p = _props(components, "MyPicksOut")
    assert _array_item_refs(p["picks"], components) == {"MyPickOut"}
    assert _types(p["next_before_id"], components) == {"integer"}
    assert _nullable(p["next_before_id"], components)


def test_vs_model_out(components):
    _assert_fields(components, "VsModelOut", {"won", "lost", "model_won", "model_lost"})
    p = _props(components, "VsModelOut")
    for count in ("won", "lost", "model_won", "model_lost"):
        assert _types(p[count], components) == {"integer"}, count
        assert not _nullable(p[count], components), count


def test_pick_record_out(components):
    _assert_fields(
        components,
        "PickRecordOut",
        {"won", "lost", "voided", "points", "accuracy", "vs_model"},
    )
    p = _props(components, "PickRecordOut")
    for count in ("won", "lost", "voided", "points"):
        assert _types(p[count], components) == {"integer"}, count
    assert _types(p["accuracy"], components) == {"number"}
    assert _nullable(p["accuracy"], components)
    assert _refs(p["vs_model"]) == {"VsModelOut"}


def test_prediction_board_user_out_uses_the_users_avatar_colors(components):
    _assert_fields(
        components,
        "PredictionBoardUserOut",
        {"id", "username", "profile_picture_key", "avatar_inner_color", "avatar_outer_color"},
    )
    p = _props(components, "PredictionBoardUserOut")
    author = _props(components, "AuthorView")
    assert _types(p["profile_picture_key"], components) == {"string"}
    assert _nullable(p["profile_picture_key"], components)
    for color in ("avatar_inner_color", "avatar_outer_color"):
        assert _enum(p[color], components) == _enum(author[color], components), color


def test_prediction_board_entry_out(components):
    _assert_fields(
        components,
        "PredictionBoardEntryOut",
        {"rank", "user", "points", "won", "lost", "accuracy", "model_won", "model_lost"},
    )
    p = _props(components, "PredictionBoardEntryOut")
    for count in ("rank", "points", "won", "lost"):
        assert _types(p[count], components) == {"integer"}, count
        assert not _nullable(p[count], components), count
    assert _refs(p["user"]) == {"PredictionBoardUserOut"}
    assert _types(p["accuracy"], components) == {"number"}
    assert _nullable(p["accuracy"], components)
    for count in ("model_won", "model_lost"):
        assert _types(p[count], components) == {"integer"}, count
        assert _nullable(p[count], components), count


def test_prediction_board_me_out(components):
    _assert_fields(
        components,
        "PredictionBoardMeOut",
        {"rank", "user", "points", "won", "lost", "accuracy", "model_won", "model_lost"},
    )
    p = _props(components, "PredictionBoardMeOut")
    assert _types(p["rank"], components) == {"integer"}
    assert _nullable(p["rank"], components)
    assert _refs(p["user"]) == {"PredictionBoardUserOut"}
    assert _types(p["accuracy"], components) == {"number"}
    assert _nullable(p["accuracy"], components)
    for count in ("model_won", "model_lost"):
        assert _types(p[count], components) == {"integer"}, count
        assert _nullable(p[count], components), count


def test_prediction_model_row_out(components):
    _assert_fields(
        components,
        "PredictionModelRowOut",
        {"model_key", "name", "points", "won", "lost", "accuracy"},
    )
    p = _props(components, "PredictionModelRowOut")
    assert _types(p["accuracy"], components) == {"number"}
    assert _nullable(p["accuracy"], components)


def test_prediction_board_out(components):
    _assert_fields(
        components,
        "PredictionBoardOut",
        {"entries", "me", "model_row", "next_before_rank"},
    )
    p = _props(components, "PredictionBoardOut")
    assert _array_item_refs(p["entries"], components) == {"PredictionBoardEntryOut"}
    assert _refs(p["me"]) == {"PredictionBoardMeOut"}
    assert _nullable(p["me"], components)
    assert _refs(p["model_row"]) == {"PredictionModelRowOut"}
    assert _nullable(p["model_row"], components)
    assert _types(p["next_before_rank"], components) == {"string"}
    assert _nullable(p["next_before_rank"], components)


def test_calibration_bin_out(components):
    _assert_fields(
        components, "CalibrationBinOut", {"low", "high", "n", "mean_forecast", "observed"}
    )
    p = _props(components, "CalibrationBinOut")
    assert _types(p["n"], components) == {"integer"}
    for value in ("low", "high", "mean_forecast", "observed"):
        assert _types(p[value], components) == {"number"}, value


def test_backtest_out(components):
    _assert_fields(
        components,
        "BacktestOut",
        {
            "first_season",
            "last_season",
            "games",
            "accuracy",
            "brier",
            "log_loss",
            "calibration",
            "ran_at",
        },
    )
    p = _props(components, "BacktestOut")
    assert _types(p["games"], components) == {"integer"}
    for value in ("accuracy", "brier", "log_loss"):
        assert _types(p[value], components) == {"number"}, value
    assert _array_item_refs(p["calibration"], components) == {"CalibrationBinOut"}


def test_live_record_out(components):
    _assert_fields(
        components,
        "LiveRecordOut",
        {"since", "games", "won", "accuracy", "brier", "calibration", "small_sample"},
    )
    p = _props(components, "LiveRecordOut")
    assert _formats(p["since"], components) == {"date-time"}
    assert _nullable(p["since"], components)
    assert _types(p["games"], components) == {"integer"}
    assert _types(p["won"], components) == {"number"}
    for value in ("accuracy", "brier"):
        assert _types(p[value], components) == {"number"}, value
        assert _nullable(p[value], components), value
    assert _array_item_refs(p["calibration"], components) == {"CalibrationBinOut"}
    assert _types(p["small_sample"], components) == {"boolean"}


def test_season_record_out(components):
    _assert_fields(
        components,
        "SeasonRecordOut",
        {"season", "games", "won", "accuracy", "calibration", "small_sample"},
    )
    p = _props(components, "SeasonRecordOut")
    assert _types(p["season"], components) == {"string"}
    assert _nullable(p["accuracy"], components)
    assert _array_item_refs(p["calibration"], components) == {"CalibrationBinOut"}


def test_prediction_model_out(components):
    _assert_fields(
        components,
        "PredictionModelOut",
        {"key", "name", "description", "mov_formula_verified", "backtest", "live", "this_season"},
    )
    p = _props(components, "PredictionModelOut")
    for text in ("key", "name", "description"):
        assert _types(p[text], components) == {"string"}, text
        assert _nullable(p[text], components), text
    assert _types(p["mov_formula_verified"], components) == {"boolean"}
    assert _nullable(p["mov_formula_verified"], components)
    assert _refs(p["backtest"]) == {"BacktestOut"}
    assert _nullable(p["backtest"], components)
    assert _refs(p["live"]) == {"LiveRecordOut"}
    assert _nullable(p["live"], components)
    assert _refs(p["this_season"]) == {"SeasonRecordOut"}
    assert _nullable(p["this_season"], components)


def test_season_ratings_out(components):
    _assert_fields(components, "SeasonRatingsOut", {"model_key", "season", "teams"})
    p = _props(components, "SeasonRatingsOut")
    assert _types(p["model_key"], components) == {"string"}
    assert _nullable(p["model_key"], components)
    assert _types(p["season"], components) == {"string"}
    assert not _nullable(p["season"], components)
    assert _array_item_refs(p["teams"], components) == {"TeamRatingOut"}
    assert not _nullable(p["teams"], components)


def test_team_rating_out(components):
    _assert_fields(components, "TeamRatingOut", {"team_id", "rating"})
    p = _props(components, "TeamRatingOut")
    for name in ("team_id", "rating"):
        assert _types(p[name], components) == {"integer"}, name
        assert not _nullable(p[name], components), name
