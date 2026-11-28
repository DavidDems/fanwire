# INFRA-011: PredictionsBatch, its queue, rule, schedule and alarms

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 40 deliverable 3 (`wiki/GeneralContext/Prompts/40-predictions-2-batch-integrations.md`).
ADR 0037 chose a separate batch Lambda behind SQS. ADR 0046 item 5 removed the
reserved concurrency the brief first proposed. ADR 0040 item 5 fixed the daily
safety run at 15:00 UTC. After this unit, the next load settles picks on its
own, with the flag still off.

## Design (settled here)

- **Where things live.** It is the notification pattern. The queue, its DLQ
  and DLQ alarm, and both rules go in `Fanwire-Messaging`
  (`infra/lib/messaging-stack.ts`): "Async plumbing independent of function code",
  `0x00a` stack table. The function and its event source mapping go in
  `Fanwire-App` (`infra/lib/app-stack.ts`). **The schedule rule is in Messaging, not
  App**, because its target is the queue. Putting it there keeps the queue
  policy beside the queue and avoids a cross-stack policy edit. It also keeps
  the App test "AccountDeletionSchedule plus the refresh schedule, nothing
  else" (`infra/test/app-stack.test.ts:513-534`) true. EventBridge schedules
  only run on the default bus, so it has no `eventBus`.
- **Why the schedule goes through the queue** and not straight to the
  function: the brief's "an SQS batch of SportsDataLoaded or schedule events".
  One entry point, one DLQ and one retry policy cover both triggers.
- **The daily payload** is `RuleTargetInput.fromObject({"detail-type": "PredictionsDailyRun", "source": "fanwire", "detail": {}})`.
  It is EventBridge-shaped, so the handler reads `detail-type` the same way
  for both (PREDICTIONS-006's `ACCEPTED_DETAIL_TYPES`). Without an input, the
  body would be AWS's "Scheduled Event", which the handler refuses.
- **Queue policy Sids.** `routeRuleToQueue` (`messaging-stack.ts:195-207`) hardcodes
  `sid: 'AllowEventBridgeRule'`. Two rules on one queue would produce two
  statements with the same Sid, which SQS rejects. Add an optional `sid`
  (default unchanged) and an optional `input`
  (`rule.addTarget({ bind: () => ({ arn: queue.queueArn, input }) })`), and
  name the schedule's statement `AllowPredictionsDailyRunSchedule`.
- **Sizing.** 5 min and 1024 MB are the brief's proposal, taken as is.
  Settlement and, from PREDICTIONS-009, an Elo replay over about 30,000 games
  fit. `CONSUMER_TIMEOUTS.predictions = 5 min` gives the queue its 6× visibility,
  1800 s (the existing convention, `messaging-stack.ts:17-21`). maxReceiveCount
  is 5: a run that found the lock held is retried every 30 minutes, about 2.5 h
  in all, before the DLQ alarms.
- **Concurrency.** No `reservedConcurrentExecutions` (ADR 0046 item 5; `0x00b`
  "The account's Lambda concurrency limit"). The SQS mapping's
  `maxConcurrency: 2` (CloudFormation `ScalingConfig.MaximumConcurrency`, whose
  minimum is 2) bounds the invocations. The settlement advisory lock is what
  stops two runs. `sqsTrigger` (`app-stack.ts:834-841`) gains an optional `opts`
  argument. The two existing calls pass nothing and synthesize as before.
- **PutEvents.** `putEventsStatement()` (`app-stack.ts:816-822`) is reused for
  `SportsDataLoad` (EVENTS-024 publishes `SportsDataLoaded`) and
  `PredictionsBatch` (PREDICTIONS-006 publishes `PicksSettled`). Both are in the
  VPC, and `PutEvents` goes through the NAT instance (`0x00a` "Egress"). Both
  need `POST_EVENT_BUS_NAME`, or `get_event_bus()` returns the in-memory
  publisher and the events go nowhere.
- **Alarms.** Nothing to hand-write. `queueWithDlq` adds the DLQ-depth alarm,
  and `alarms()` walks the construct tree, so Errors and Throttles on
  PredictionsBatch come with the function (`app-stack.ts:398-411`). That makes
  25 + 3 = 28.

## Tests

Extend `infra/test/app-stack.test.ts`, `messaging-stack.test.ts` and `alarms.test.ts`
in place. Find resources by what they are (handler command, `purpose` tag, rule
pattern), never by generated logical id, as those files already do. Write the
new assertions first (red), and update the existing counts (seven → eight
image functions, 2 → 3 mappings, 4 → 6 queues, 25 → 28 alarms) in the same red
commit.

## Traps

- **The 'no other function is told about the bucket' and 'SportsDataLoad
  environment' tests** (`app-stack.test.ts:710-725`) compare the load's env with
  Migration's. Account for `POST_EVENT_BUS_NAME` explicitly. Don't loosen the
  comparison.
- **The load's statement-count test** expects 6 (`app-stack.test.ts:727-742`),
  and INFRA-010 may already have changed that statement. Assert
  `PublishDomainEvents` by Sid and add one to whatever count main holds.
- **`local-dispatch-env.test.ts`**: never give the new function `ENVIRONMENT`.
- **`EventSourceMapping.maxConcurrency`** is the `aws-cdk-lib` prop name. Check
  that the pinned version (2.277) synthesizes `ScalingConfig`. No dependency
  bump is allowed.
- **The CMK.** An encrypted queue needs EventBridge to use the key. The key
  policy already allows `events.amazonaws.com` for `rule/*` in this
  account/region (`0x00a`), so the new rules are covered. Don't edit
  `Fanwire-Data`.
- **Stack order.** The App imports the queue's ARN from Messaging, as it does
  for the notification queue. Changing `PostEventBus`'s `description` (to
  name SportsDataLoaded and PicksSettled) is an in-place update. Don't change
  `eventBusName`.
- Roles: tests are `test_agent`, `infra/lib/**` is `code_agent`, docs are `context_maintainer`.

## Director follow-ups

- `wiki/CodeContext/Standards/aws-stack.md` "Lambda" and "SQS" lines: the
  predictions consumer and queue.
- `wiki/CodeContext/Standards/build-deployment-post-deploy.md`, if the
  post-deploy checks list DLQs: add the Predictions DLQ.
