# EVENTS-024: SportsDataLoad publishes SportsDataLoaded

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 40 deliverable 1 (`wiki/GeneralContext/Prompts/40-predictions-2-batch-integrations.md`,
ADR 0037). Settlement has to run soon after new results land. The load is the
one place that knows they have landed, so it tells the bus, and
`PredictionsBatch` (PREDICTIONS-006, INFRA-011) listens. This is the first
event `events/` publishes. Until track 38 loads, the daily Kaggle refresh's
load is the trigger (ADR 0046 item 1).

## Design (settled here)

- **The shape:** `{"seasons": [...sorted], "source": "kaggle" | "scraper", "games_written": int}`,
  plus `published_at` (added by `PostEventBus.publish`, `backend/app/eventbus.py:133`).
  `games_written` is `sum(r.games_loaded + r.games_updated for r in report.seasons.values())`.
  `SeasonReport` is at `backend/app/events/nba_history.py:225`, and `games_updated` is
  counted at `:923`, where a stored game gained a box score or changed. A
  load that wrote nothing still publishes, with 0. The batch is cheap, and
  "every load produces an event" is the observable the track's Done needs.
- **Names follow the existing conventions.** Detail-type `SportsDataLoaded`,
  a constant beside its one publish call (the `POST_CREATED` pattern,
  `app/posts/facade.py`). The EventBridge `source` is `PostEventBus.SOURCE`,
  `"fanwire"`, which `publish()` always sets. No rule filters on source
  (`NotificationRule` and INFRA-011's `PredictionsRule` match the detail-type only).
- **The source value.** `DEFAULT_LOAD_SOURCE = "kaggle"`. EVENTS-021 adds an
  optional `"source"` key with an allowlist. If it has merged, use the value
  its validation returns. If it has not, `_seasons` still demands exactly one
  key, and every event publishes `"kaggle"`.
- **After the commit.** `load_nba_history` commits once at its end
  (`nba_history.py:480`). Publish after the `with (_load_lock(engine), tempfile...)`
  block in `handler` (`load_handler.py:212-231`) and after `engine.dispose()`,
  i.e. after the `try/except/finally`, before the conflict logging and
  `metrics.flush_metrics()`. The lock is released by then. The batch takes
  its own lock, not this one.
- **A failed publish never fails the load.** Wrap the bus call (and the
  `_event_bus()` call, which builds a boto3 client) in `try/except Exception`.
  Log `"SportsDataLoaded was not published"` with
  `reason = f"{type(exc).__name__}: {redact(str(exc), database_url)}"`, and
  emit `SportsDataLoadedPublishFailed=1`. The daily 15:00 UTC run is the safety
  net (ADR 0040 item 5). `PutEvents` can answer 200 with a failed entry.
  `EventBridgePublisher` already raises `EventBridgePublishError` on
  `FailedEntryCount > 0` (`eventbus.py:116`), so that case lands in the same
  `except`.
- **The metric** is emitted 0 on success so an alarm could later watch it,
  the same as `GamesConflicting`. No alarm is added in this track; the brief
  doesn't ask for one.
- **The bus comes from `get_event_bus()`** (`backend/app/dependencies.py:67`): with
  `POST_EVENT_BUS_NAME` it is EventBridge, in `backend-dev` it is local
  dispatch (the notifications consumer ignores an unknown detail-type), and
  otherwise it is in-memory. The module-level `_event_bus` seam is what tests
  replace. Don't wire a publisher in `load_handler`: that would be a second
  composition root.

## Tests (in `backend/tests/events/test_load_handler.py`, or a new `test_load_handler_event.py` beside it)

Reuse the file's fixtures (`env`, `engine`, `uploaded`, `scratch`, the moto S3
bucket). An autouse fixture should patch `load_handler._event_bus` in every
test, so no test reaches `get_settings()`'s cache. Cases:

- one event on success, with the exact detail, the seasons sorted (send `["2025-26", "2024-25"]`);
- `games_written` on a first load equals the games count, and a second identical run publishes `0`;
- nothing published for each failure path (bad event, unset bucket, locked, missing object, dataset error);
- a raising publisher: the return value equals the one from a clean run, rows are present, the error log line and metric 1 appear, and nothing raises;
- the lock is free and the rows are visible from a fresh session at publish time;
- the leak canary in a publisher's exception message never reaches the logs;
- `SportsDataLoadedPublishFailed` is 0 on a clean publish (capture the EMF output from `capsys`, as the existing `GamesConflicting` tests do).

## Traps

- `get_settings()` is `lru_cache`d. The tests set the environment with
  `monkeypatch.setenv` and build `Settings()` directly (`_config`). Calling
  `get_event_bus()` from a test without the seam can return a publisher built
  from another test's settings. Patch the seam.
- The existing tests call `_no_aws`, which replaces `load_handler.boto3.client`.
  The bus is built after the load, from `app.dependencies`' own boto3, so
  those tests are unaffected. Don't move the bus construction earlier.
- Keep the publish out of the `_load_lock` block. Inside it, a slow
  `PutEvents` through the NAT instance would hold the load lock longer, and a
  failure would be handled by the load's `except Exception`, which reports
  the load as failed.
- `metrics.flush_metrics()` must run once, with both metrics.
- Roles: tests are `test_agent`, `load_handler.py` is `code_agent`, the module docs are `context_maintainer`.

## Director follow-ups

- `wiki/CodeContext/Standards/aws-stack.md` line 51 lists today's publishers. It gains
  `events/` → `SportsDataLoaded` in the track's Director PR.
