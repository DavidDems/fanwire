# INFRA-012: the predictions launch, `PREDICTIONS_ENABLED=true` on the Api function

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0040 item 18: the launch comes when track 43 is done. Its last unit
switches `PREDICTIONS_ENABLED` on, and the human's deploy approval is the
launch control. There is no announcement post.

ADR 0046 item 1 adds the start gate: settlement is timely only once the
scraper (`38`) is live. Before then a pick settles only on the daily Kaggle
refresh, which would make the launch look broken.

## Design

- **One variable, one function.** `PREDICTIONS-001` reads
  `PREDICTIONS_ENABLED` in `app.settings`. Pydantic parses `"true"` as
  `True`, the way `ACCOUNT_LIFECYCLE_ENABLED: 'true'` already works
  (`app-stack.ts:154`, `backend/app/settings.py:63`).
- **The flag gates routes.** Every `/predictions` route answers 404 while it
  is off. So it belongs to the Api function alone.
- **It is not in `common`.** Putting it there would put it on Media,
  Notifications and the reconciler, which never serve those routes.
- **`PredictionsBatch` settles regardless.** Track 40 deployed it with the
  flag off, and its "Done" is a run with the flag off. So the test pins its
  absence too.
- **The frontend needs no change.** Every predictions surface (FRONTEND-061's
  switch, the gated Rankings nav item, the profile, the rail card) appears
  when the API stops answering 404. The SPA is the same build before and
  after.

## The human's post-deploy checks (copy into the PR body)

Each command is one PowerShell line. The SSO token may have expired
(`aws sso login` first). The order matters: a step relies on the ones before
it.

1. Approve this PR's deploy in GitHub Actions (`deploy.yml`, the
   `production` environment), then wait for the run to go green, smoke check
   included:

   ```powershell
   gh run watch (gh run list --workflow deploy.yml --limit 1 --json databaseId --jq ".[0].databaseId")
   ```

2. Sign in to the workload account:

   ```powershell
   aws sso login --profile fanwire-workload
   ```

3. Exactly one function, the Api, has the flag on:

   ```powershell
   aws lambda list-functions --profile fanwire-workload --region ca-central-1 --query "Functions[?Environment.Variables.PREDICTIONS_ENABLED=='true'].FunctionName" --output text
   ```

4. The record route answers 200 with the featured model, its backtest and
   its live block:

   ```powershell
   Invoke-RestMethod https://fanwire.daviddems.com/api/predictions/model | ConvertTo-Json -Depth 6
   ```

5. The season's global board answers 200 (it may be empty):

   ```powershell
   Invoke-RestMethod "https://fanwire.daviddems.com/api/predictions/leaderboards?board=points&period=season&key=2026-27&scope=global" | ConvertTo-Json -Depth 6
   ```

6. In the browser, signed in: Rankings is in the nav, and the Schedule's
   upcoming card shows "Our prediction" and the two pick buttons. Pick a game
   before its tip-off, see "Locks … ET", and after tip-off see "Locked".
7. After that game's result loads (the next scraper sweep, or the 15:00 UTC
   daily run at the latest), the account has a "Your picks: …" notification
   whose link opens "Your picks". Its points show on Rankings > Points > This
   month (if below the minimum: on Following, and the pinned row's "N more
   picks to qualify").
8. A second account that follows the first sees it on Rankings > Following.
9. From "Your picks", Share the settled pick, post it, and see the pick
   preview on the feed card.
10. `/predictions/model` shows the backtest and the live record.
11. No alarm is firing, and the predictions DLQs are empty (this prints
    nothing when all is well):

    ```powershell
    aws cloudwatch describe-alarms --state-value ALARM --profile fanwire-workload --region ca-central-1 --query "MetricAlarms[].AlarmName" --output text
    ```

**Rollback.** Revert this PR and approve that deploy. The routes answer 404
again and the UI hides itself. Picks, the ledger and shared posts stay in the
database, and the shared posts show "Pick unavailable" until the flag is back
on. Whether a preview is returned with the flag off is POSTS-011's choice;
check it.

## Traps

- `functionByCommand` in `account-lifecycle.test.ts` is file-local. Copy the
  ten lines or move them to `test/helpers.ts` (allowed: `infra/test/**` is
  this unit's only test path, but `helpers.ts` is not granted, so copying is
  simpler).
- The PredictionsBatch function's command is whatever INFRA-011 set (likely
  `app.predictions.lambda_handler.handler`). The "no other function" assertion
  walks every function, so it needs no name.
- Synth runs with `DOMAIN_MODES`. Assert in each mode, as the lifecycle test
  does.
- Nothing here waits on a migration: the deploy runs the Migration Lambda
  itself (ADR 0044), and the tables are already there from track 39.

## Director launch follow-ups (restricted trees, the Director's launch PR after the checks pass)

- `wiki/GeneralContext/index.md`:
  - "Current state": predictions are live, with the date;
  - the prompt list (line 89, "`39`–`44`, the predictions tracks"): only `44`
    remains, parked as the follow-on (ADR 0046 item 2).
- `wiki/GeneralContext/Timeline/` (the current month's volume): one line, the
  launch date and "predictions live (tracks 39–43, INFRA-012)".
- `wiki/GeneralContext/Architecture/business-rules.md`: the "Predictions"
  section (written by track 39's Director PR) marked live. It has no such
  section today, so if 39 didn't add one, write it from `0x09` and ADRs
  0038–0040.
- Delete the briefs:
  - `Prompts/39-predictions-1-backend-core.md`;
  - `Prompts/39-predictions-data.md`;
  - `Prompts/39-predictions-design.md`;
  - `Prompts/40-predictions-2-batch-integrations.md`;
  - `Prompts/41-predictions-3-elo-model.md`;
  - `Prompts/41-elo-model-spec.md`;
  - `Prompts/42-predictions-4-pick-ui.md`;
  - `Prompts/43-predictions-5-boards-launch.md`.

  Add each to `RETIRED` in `.ai/tests/test_prompt_lifecycle.py`.
- `Prompts/29-outstanding-work.md`: the table loses rows P1–P5. If `38` is
  also done and `44` stays parked, the rule "when the last track in this
  table is done, delete this file" applies.
- References to the deleted briefs: ADR 0038 (lines 8 and 43,
  `Prompts/39-predictions-design.md`) and ADR 0040 (lines 8 and 46) name them
  in backticks. ADRs are records, so leave them, but check that `docs lint`
  doesn't flag them. Rewrite `.ai/graph.json` (the docs graph) if it lists
  them, and update `.ai/tasks/PREDICTIONS-007/brief.md` if its link is a real
  link.
- `TODO/02-backlog.md`: delete the rows "Predictions track 39" to "Predictions
  track 43" (lines 79–83) and the paragraph above them that refers to them.
- `44-predictions-6-ai-model.md`: becomes the live predictions brief, still
  parked until the human starts it.
