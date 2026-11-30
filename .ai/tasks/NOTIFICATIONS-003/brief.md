# NOTIFICATIONS-003: the picks_settled notification

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 40 deliverable 4 (`wiki/GeneralContext/Prompts/40-predictions-2-batch-integrations.md`).
ADR 0037 adds a fourth type besides follow, reply and repost, in-app only.
ADR 0040 items 6–7 fix its wording and say a lone void notifies on its own.
PREDICTIONS-004's `settlement.publish` publishes `PicksSettled` (from
`predictions_run.py settle` today, PREDICTIONS-006's batch later), and this
unit consumes it. FRONTEND-068 renders the row. It is pulled forward to run
with the UI (ADR 0049): in dev, a hand `settle` publishes through the
in-process dispatcher, so the row appears as soon as this unit lands.

## Design (settled here)

- **The wording lives in the frontend**, as it does for the other three types:
  `describe(type, …)` in `frontend/src/features/notifications/NotificationRow.tsx:112-140`.
  The API returns `type`, `actor_user_id` and `reference_id`
  (`backend/app/notifications/schemas.py:23-31`), and the client writes the
  sentence. So the backend stores and returns the **numbers**, and FRONTEND-068
  writes "Your picks: 6 won, 4 lost · +68 points" / "· 1 not counted" / "Your
  pick for BOS–MIA was not counted: the game was postponed." The lone-void
  line needs the game, so the row keeps `void_nba_game_id`, and the frontend
  resolves the teams (`GET /predictions/games/{nba_game_id}`, PREDICTIONS-005).
- **Typed columns, not a JSON blob.** `0x05` "Explicit over implicit". Five
  nullable columns, all null on the other types. A CHECK keeps the four counts
  all-or-none. The detail's `season` is not stored: no wording uses it, and the
  click goes to the user's picks (ADR 0040 item 6).
- **`reference_id` is null** (brief 40). **`actor_user_id` = the recipient.**
  The column is `NOT NULL` with an FK to `users` (`backend/app/notifications/models.py:66`). Making it
  nullable would change `NotificationOut.actor_user_id` to `int | None` for
  every type and break the frontend's actor query. The consumer's self-skip
  (`consumer.py:127`) must therefore not run for this type. Branch before it.
- **The enum stores names.** `Enum(NotificationType, name="notification_type")`
  stores `FOLLOW`/`REPLY`/`REPOST` (`backend/app/notifications/models.py:22-25`, migration `a3f7c2e19b4d`).
  The new label is `'PICKS_SETTLED'`, not `'picks_settled'`.
- **ADD VALUE inside Alembic's transaction.** Postgres ≥ 12 allows
  `ALTER TYPE … ADD VALUE` in a transaction, but the new value can't be
  *used* in that same transaction ("unsafe use of new value"). `env.py` runs
  each upgrade in one transaction (`backend/alembic/env.py:61,83`). So the CHECK
  must not mention `'PICKS_SETTLED'` (it doesn't need to), and the migration
  test inserts its rows in a later transaction. Don't reach for
  `autocommit_block()`: it would commit mid-upgrade under `app.migrate`'s lock.
- **Downgrade can't drop an enum value.** Rebuild the type, which is
  Postgres's only way out: delete the `PICKS_SETTLED` rows, drop the columns,
  `ALTER TYPE notification_type RENAME TO notification_type_old`, create
  `notification_type` with the three names, `ALTER TABLE notifications ALTER COLUMN type TYPE notification_type USING type::text::notification_type`,
  `DROP TYPE notification_type_old`.
- **No email.** The type is in-app only (ADR 0037). Skip the email branch
  for it. `email.py`'s `_SUBJECT_BY_TYPE` has no entry for it and must never
  be reached with one (a `KeyError` there would be swallowed and logged as a
  send failure).
- **Fences.** `fence_users(session, [user_id])`, the same call as the other
  types. A deactivated user gets no row (`allow_inactive` stays False), and a
  user being deleted gets none. A missing user is `MissingReferenceError` →
  INFO no-op. This keeps the account-deletion race behaviour of `USERS-008`.
- **At-least-once.** SQS can deliver an event twice, and the existing types
  already accept a duplicate row in that case. This type does the same, and
  settlement publishes (from `predictions_run.py settle` today,
  PREDICTIONS-006's batch later) only after a commit that changed something,
  so a rerun publishes nothing.

## Tests

- `backend/tests/notifications/test_consumer.py`: the event → row, the void id rule (one void alone; one void plus a win; two voids alone → null), no email, the three fences, the malformed detail.
- `backend/tests/notifications/test_routes.py`: the `picks` object, null on other types; clear.
- `backend/tests/notifications/test_lambda_handler.py`: the SQS path.
- `backend/tests/notifications/test_local_dispatch.py`: the in-process path through `get_event_bus()`.
- `backend/tests/notifications/test_models.py`: the CHECK.
- `backend/tests/test_migrations_notification_picks_settled.py`: the round trip.
- `infra/test/messaging-stack.test.ts:42-46`: the rule's detail types.
- The account-removal case: wherever `remove_account_notifications` is tested now (`backend/tests/users/test_account_deletion_contract.py`).

## Traps

- **Test fixtures that assert the closed set** (`{follow, reply, repost}`, for
  example in `test_models.py` or the OpenAPI schema tests) go red for the
  wrong reason. Grep for them and update them in the red commit.
- **`openapi-drift`** (`.github/workflows/test-agent.yml:328-363`) regenerates both
  `backend/openapi.json` and `frontend/src/api/schema.d.ts`. Commit both. The
  `type` union in `schema.d.ts` gains `"picks_settled"`, and `NotificationRow`'s
  `default:` branch renders a generic row until FRONTEND-068.
- The migration's revision id is fixed (`e4b7d1a9c3f6`) so the test can find
  it. Its `down_revision` is whatever single head main has, because track 38
  and 39 units add revisions in parallel.
- The infra half is one line, but `messaging-stack.test.ts` and
  `0x00-architecture.md` quote the old list. Update both.
- Roles: tests (backend and `infra/test`) are `test_agent`. Models, consumer,
  schemas, the migration, `openapi.json`, `schema.d.ts` and
  `messaging-stack.ts` are `code_agent`. Docs are `context_maintainer`.

## Director follow-ups

- `wiki/GeneralContext/Architecture/business-rules.md` "Notifications": the fourth type, in-app only (brief 40 deliverable 6).
- `wiki/CodeContext/Standards/aws-stack.md` line 51: the consumer subscribes to `PicksSettled` too.
