# PREDICTIONS-006: the PredictionsBatch handler

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 40 deliverable 2 (`wiki/GeneralContext/Prompts/40-predictions-2-batch-integrations.md`,
ADR 0037). Settlement exists after PREDICTIONS-004, but only as a function and a
CLI. This unit makes it a Lambda entry point that INFRA-011 wires to a queue
fed by `SportsDataLoaded` (EVENTS-024) and a daily 15:00 UTC schedule (ADR 0040
item 5). It also adds the hook that track 41's model plugs into (PREDICTIONS-009).

## Design (settled here)

- **The shape mirrors `app.notifications.lambda_handler`** (`backend/app/notifications/lambda_handler.py:53-79`):
  `open_session()`, a `try/finally` close, `json.loads(record["body"])`,
  `["detail-type"]`, `{"batchItemFailures": [...]}`. One difference: the
  notifications handler runs work per record, and this one parses every
  record first, then does **one** run for all the valid records. Settlement
  is a whole pass, so batch size 10 with collapsing is cheaper than ten passes.
- **Failure means every valid record fails.** The run is shared, so a failed
  run (lock held, settlement error, hook error) puts every valid record's
  `messageId` in `batchItemFailures`. SQS redelivers them after the visibility
  timeout (INFRA-011: 30 min, 6 × the 5-minute timeout) and the DLQ alarm
  catches a persistent failure. A malformed record fails alone. The handler
  never raises, so these failures don't show in the Errors alarm; the DLQ
  alarm is the signal.
- **The lock.** One run holds `PREDICTIONS_LOCK_KEY` across settle, publish
  and the hook. PREDICTIONS-004 defines the key and the lock helper (read
  `0x09-predictions.md` for its landed names). Take the lock **once**. If
  `settlement.run` takes the lock itself, don't wrap it in a second helper on
  another connection, which would make `run` find its own lock held. Either
  call a variant of `run` that assumes the lock, or hold the lock through the
  helper the CLI uses and pass the locked session in. Fail fast
  (`pg_try_advisory_lock`), like `app.events.load_handler._load_lock`
  (`backend/app/events/load_handler.py:145-162`), never block. Lambda's
  `maxConcurrency` is 2 (INFRA-011), so two invocations can overlap, and the
  lock is what stops two runs (ADR 0046 item 5).
- **Why redeliver on a held lock** instead of dropping: the running pass may
  have read the games before this load committed. A redelivered message runs
  again in 30 minutes, and settlement is safe to rerun.
- **PicksSettled.** The detail-type `"PicksSettled"` is a constant in
  `app.predictions`, owned by its publisher. Detail:
  `{"user_id", "season", "won", "lost", "voided", "points", "voided_nba_game_ids"}`.
  It is `39-predictions-data.md`'s shape plus `voided_nba_game_ids`, which
  NOTIFICATIONS-003 needs for ADR 0040 item 7's "Your pick for BOS–MIA was not
  counted". `points` is the run's net ledger change for the user. It can be
  negative (a correction's reversal) or 0 (a void-only run). Build the
  per-user summary from what `settlement.run` returns. If PREDICTIONS-004's
  result type doesn't carry enough, extend it here: `app/predictions/**` is
  allowed.
- **Publish after commit**, as `PublishPostFacade` does (`backend/app/posts/facade.py:155`).
  A publish failure can't be retried usefully, because the rerun settles
  nothing new and publishes nothing. So it is logged and counted
  (`PicksSettledPublishFailed`, `Fanwire/Predictions`), and the records
  succeed. The user loses one notification, and the picks stay correct.
- **The hook.** `run_model_step(session)` does nothing until PREDICTIONS-009
  fills it. It is the `PredictionModel` seam named in `gof-patterns.md`'s
  Strategy entry (track 39's doc change). Keep it a plain function, not a
  class hierarchy: YAGNI until 009.
- **The flag.** `PREDICTIONS_ENABLED` gates the HTTP routes only. The batch
  runs with it off, so the deployed Done ("settled 0 picks, 0 voided") is
  observable before launch.

## Tests (`backend/tests/predictions/test_batch_handler.py`)

Build SQS events by hand:
`{"Records": [{"messageId": "m1", "body": json.dumps({"detail-type": "SportsDataLoaded", "source": "fanwire", "detail": {...}})}]}`.
Seed picks and games with the helpers PREDICTIONS-003/004 left in
`backend/tests/predictions/`. Patch `batch_handler._event_bus` to return
`PostEventBus(InMemoryEventPublisher())`, and override the session through
`app.dependencies`' factory the way the notifications Lambda tests do
(`backend/tests/notifications/test_lambda_handler.py`). Cases: the criteria, one
test each. Lock tests follow `test_the_lock_is_held_during_the_load_and_released_after`
and `test_a_second_load_fails_fast_while_one_holds_the_lock`
(`backend/tests/events/test_load_handler.py:315-366`).

## Traps

- `messageId`, not `receiptHandle`, is the `itemIdentifier`.
- A daily-run record has `"detail": {}`. Never index into `detail`; the run
  doesn't need it.
- The redaction rule (`app.migrate.redact`) applies to every logged exception
  message, because psycopg puts the connect string in its errors. Log the
  publish failure's type only, as `notifications.consumer` does for email.
- Don't import `app.events.load_handler` for its constant. Match on the
  `"SportsDataLoaded"` string, the event's contract (the notifications
  consumer keeps its own `POST_CREATED` the same way).
- `get_settings()` is cached across tests. Clear it, or use the conftest
  pattern (`backend/tests/conftest.py:120-170`).
- Roles: tests are `test_agent`, `app/predictions/**` is `code_agent`, `0x09` is `context_maintainer`.

## Director follow-ups

- `wiki/CodeContext/Standards/aws-stack.md` "EventBridge"/"SQS" lines: the new
  publisher (`predictions/` → `PicksSettled`) and consumer queue, in the track's
  Director PR.
