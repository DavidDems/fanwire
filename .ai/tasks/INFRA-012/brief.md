# INFRA-012: the predictions launch, `PREDICTIONS_ENABLED=true` on the Api function

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0040 item 18: one unit switches `PREDICTIONS_ENABLED` on, and the
human's deploy approval is the launch control. There is no announcement post.

ADR 0049 item 3 sets when: **right after the last UI unit**
(`FRONTEND-068`), without waiting for the rest of track 40, for track 41 or
for the scraper (`38`) being live. It amends ADR 0040 item 18 and ADR 0046
item 1. The human accepted what that means for the testers:

- until track 40's batch (`INFRA-011`) deploys, production picks don't
  settle: `predictions_run.py settle` runs only where the database is
  reachable. Picks read "Locked" after their games; the first batch run
  settles every open pick at once;
- until track 41, production has no forecasts: "Our prediction" renders
  nothing, every pick is worth 10, and the record page shows its empty
  states.

## Design

- **One variable, one function.** `PREDICTIONS-001` reads
  `PREDICTIONS_ENABLED` in `app.settings`. Pydantic parses `"true"` as
  `True`, the way `ACCOUNT_LIFECYCLE_ENABLED: 'true'` already works
  (`app-stack.ts:154`, `backend/app/settings.py:63`).
- **The flag gates routes.** Every `/predictions` route answers 404 while it
  is off. So it belongs to the Api function alone.
- **It is not in `common`.** Putting it there would put it on Media,
  Notifications and the reconciler, which never serve those routes.
- **`PredictionsBatch` settles regardless.** When track 40 deploys it (before
  or after this unit), it runs with the flag off, and its "Done" is a run
  with the flag off. The "no other function" walk pins its absence once it
  exists.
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

4. The record route answers 200 (before `PREDICTIONS-010` deploys, every
   field is null):

   ```powershell
   Invoke-RestMethod https://fanwire.daviddems.com/api/predictions/model | ConvertTo-Json -Depth 6
   ```

5. The season's global board answers 200 (it may be empty):

   ```powershell
   Invoke-RestMethod "https://fanwire.daviddems.com/api/predictions/leaderboards?board=points&period=season&key=2026-27&scope=global" | ConvertTo-Json -Depth 6
   ```

6. In the browser, signed in: Rankings is in the nav, and the Schedule's
   upcoming card shows the two pick buttons ("+10" each, and no "Our
   prediction" line, until track 41). Pick a game before its tip-off, see
   "Locks … ET", and after tip-off see "Locked".
7. From "Your picks", Share the open pick, post it, and see the pick preview
   on the feed card.
8. `/rankings` and `/predictions/model` load and show their empty states.
9. No alarm is firing (this prints nothing when all is well):

    ```powershell
    aws cloudwatch describe-alarms --state-value ALARM --profile fanwire-workload --region ca-central-1 --query "MetricAlarms[].AlarmName" --output text
    ```

**Later checks, not this PR's.** The settled notification, points on the
boards and the Following board need track 40's batch (brief 40 "Done"); the
forecast, the record and the ghost row need track 41 (brief 41 "Done").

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
- PredictionsBatch may not exist yet (INFRA-011 can land after this unit).
  The "no other function" assertion walks every function, so it needs no
  name either way.
- Synth runs with `DOMAIN_MODES`. Assert in each mode, as the lifecycle test
  does.
- Nothing here waits on a migration: the deploy runs the Migration Lambda
  itself (ADR 0044), and the tables are already there from track 39.

## Director launch follow-ups (restricted trees, the Director's launch PR after the checks pass)

- `wiki/GeneralContext/index.md`:
  - "Current state": predictions are live, with the date, settling only once
    track 40's batch deploys and forecasting only once track 41 runs;
  - the prompt list ("`39`–`44`, the predictions tracks"): `40` and `41`
    remain, and `44` stays parked (ADR 0046 item 2).
- `wiki/GeneralContext/Timeline/` (the current month's volume): one line, the
  launch date and "predictions live (tracks 39, 42, 43, INFRA-012)".
- `wiki/GeneralContext/Architecture/business-rules.md`: the "Predictions"
  section (written by track 39's Director PR) marked live. It has no such
  section today, so if 39 didn't add one, write it from `0x09`, `0x09a` and
  ADRs 0038–0040 and 0049.
- Delete the briefs of the finished tracks:
  - `Prompts/39-predictions-1-backend-core.md`;
  - `Prompts/42-predictions-4-pick-ui.md`;
  - `Prompts/43-predictions-5-boards-launch.md`.

  Add each to `RETIRED` in `.ai/tests/test_prompt_lifecycle.py`. Keep
  `39-predictions-data.md`, `39-predictions-design.md`, `40-…`, `41-…` and
  `41-elo-model-spec.md` while tracks 40 and 41 run; they go when the last of
  those finishes.
- `Prompts/29-outstanding-work.md`: the table loses rows P1, P4 and P5.
- References to deleted briefs, at each deletion (now and after 40 and 41):
  ADR 0038 (lines 8 and 43,
  `Prompts/39-predictions-design.md`) and ADR 0040 (lines 8 and 46) name them
  in backticks. ADRs are records, so leave them, but check that `docs lint`
  doesn't flag them. Rewrite `.ai/graph.json` (the docs graph) if it lists
  them, and update `.ai/tasks/PREDICTIONS-007/brief.md` if its link is a real
  link.
- `TODO/02-backlog.md`: delete the rows "Predictions track 39", "42" and
  "43"; rows 40 and 41 stay until their tracks finish.
