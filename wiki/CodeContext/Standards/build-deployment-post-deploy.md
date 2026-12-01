---
type: runbook
---

# After a deploy: migrations and sports data

The deploy workflow runs the migrations itself ([[wiki/CodeContext/Standards/build-deployment|Build & Deployment]] "Automated deploy" step 4, ADR 0044); it does not load sports data. The human runs the sports-data load by hand, and the migrations only as the fallback below.

## Run migrations

**This is the fallback.** A deploy runs the migrations as its own step; use this only when that step could not run (a run cancelled between `cdk deploy` and the step, or a run to re-check). "Which revisions ran?" is answered by the `Fanwire-App-Migration` log group, which never expires. Run these in order, in one PowerShell window:

1. Find the function:
   ```powershell
   $migration = 'Fanwire-App-Migration'
   ```
2. Invoke it and print its answer, which must name the new head revision:
   ```powershell
   aws lambda invoke --profile fanwire-workload --region ca-central-1 --function-name $migration "$env:TEMP\migrate.json"; Get-Content "$env:TEMP\migrate.json"
   ```

Success: the answer names the new head revision.

## Stage the runtime database login

1. Merge and approve the DataStack and grants release first. Wait for its migration and existing feed smoke check to pass. Keep the AppStack caller switch in a separate release until step 4 succeeds.
2. Use an owner-approved private connection to the Fanwire RDS endpoint. For a forwarded connection, keep the tunnel open and record its local port. The [restore drill](../../GeneralContext/Architecture/incident-runbook-restore.md) describes forwarding to a disposable restore. Its temporary network rules belong to that restore. Use an RDS CA bundle from the owner's trusted certificate store for server verification.
3. From the repository root, select the workload profile and read the migration credential ARN from the migration Lambda configuration. This reads a locator.

   ```powershell
   $env:AWS_PROFILE = 'fanwire-workload'
   ```

   ```powershell
   $migrationSecret = aws lambda get-function-configuration --region ca-central-1 --function-name Fanwire-App-Migration --query 'Environment.Variables.DATABASE_SECRET_ARN' --output text
   ```

4. Run the owner helper with the backend virtual environment. Supply the local forwarded port and RDS CA bundle when prompted. The helper creates the login if needed, installs grants as the migration owner, sets its SCRAM verifier and opens a second connection as the runtime login. Expect the message `Runtime login and privileges verified.` Stop the release on any other result. Close the tunnel and remove any temporary access used for provisioning.

   ```powershell
   & ./backend/.venv/Scripts/python.exe backend/scripts/provision_runtime_database.py --migration-secret $migrationSecret --forward-port (Read-Host 'Local forwarded port') --ca-file (Read-Host 'RDS CA bundle path')
   ```

5. Approve the AppStack switch. Verify the migration, feed read and an approved synthetic profile write through the API. Check the first authorized media scan, notification, sports-data load and account-deletion reconciliation for database permission errors. Record the function revisions and outstanding observations in the release.
6. If authorization or a write fails, roll back the AppStack switch to the staging release. Keep the retained runtime secret and staged grants for diagnosis. The migration owner can serve existing rows throughout rollback. Redeploy the switch only after the failed operation passes with the runtime login on disposable data.

## Load sports data

Since `EVENTS-008` a daily rule runs `SportsDataRefresh` (09:00 UTC), which downloads the dataset's files into `SportsDataBucket` and invokes `SportsDataLoad` for the current season. **This section is the manual fallback**, and the way to load any other season. The one-time setup is storing the Kaggle token with `aws secretsmanager put-secret-value --secret-id fanwire/kaggle-api-token`, from a masked `Read-Host -AsSecureString` prompt so the value never reaches chat or shell history. To run the refresh now, invoke `SportsDataRefresh` with the event `{}` and a CLI read timeout above its 10 minutes (the pattern of step 5 below); the load follows asynchronously. A `GamesConflicting` alarm means the load skipped a game whose score or teams disagree with the dataset; the game stays as stored (`0x02b`). `SportsDataLoad` is still invoked by hand, like `Migration`, when a season needs loading directly. The human loads the live database by hand, from one PowerShell window, because later steps use the variables earlier ones set. Run the steps in order:

1. Find the bucket. `$bucket` then prints its name.
   ```powershell
   $bucket = aws cloudformation describe-stacks --profile fanwire-workload --region ca-central-1 --stack-name Fanwire-Storage --query "Stacks[0].Outputs[?OutputKey=='SportsDataBucketName'].OutputValue" --output text
   ```
2. Upload the four files the loader reads (about 440 MB) under `nba-eoin/`. The bucket encrypts with the CMK, so the upload needs `kms:GenerateDataKey` on it as well as `s3:PutObject`. An `AccessDenied` that names KMS means the profile lacks it.
   ```powershell
   foreach ($f in 'Games.csv','PlayerStatistics.csv','TeamStatistics.csv','Players.csv') { aws s3 cp "C:\data\nba\$f" "s3://$bucket/nba-eoin/$f" --profile fanwire-workload --region ca-central-1 }
   ```
   Also upload the current season's schedule, `LeagueSchedule<YY>_<YY>.csv` (`EVENTS-014`). The load reads it for each season in the event; a missing file leaves that season's stored schedule as it was. Upload only files in the 2025-26 / 2026-27 header shape: `LeagueSchedule24_25.csv` fails the load as a `DatasetError`. For 2026-27:
   ```powershell
   aws s3 cp "C:\data\nba-refresh\LeagueSchedule26_27.csv" "s3://$bucket/nba-eoin/LeagueSchedule26_27.csv" --profile fanwire-workload --region ca-central-1
   ```
3. Find the function. `$fn` then prints a name containing `SportsDataLoad`.
   ```powershell
   $fn = aws lambda list-functions --profile fanwire-workload --region ca-central-1 --query "Functions[?contains(FunctionName,'SportsDataLoad')].FunctionName" --output text
   ```
4. Write the event to a file. PowerShell 5.1 strips the double quotes from a JSON argument passed to `aws`, so the event never goes on the command line. Start with one season:
   ```powershell
   Set-Content -Encoding ascii -Path "$env:TEMP\load.json" -Value '{"seasons":["2025-26"]}'
   ```
5. Invoke it, with a read timeout above the function's 15 minutes. The CLI's default is 60 s, and on a timeout it retries the invoke. The function's advisory lock refuses that second load, but the first one's report is lost.
   ```powershell
   aws lambda invoke --profile fanwire-workload --region ca-central-1 --function-name $fn --payload "fileb://$env:TEMP\load.json" --cli-read-timeout 900 --cli-connect-timeout 60 "$env:TEMP\load-report.json"; Get-Content "$env:TEMP\load-report.json"
   ```
6. Read the result. If the CLI's output shows `"FunctionError": "Unhandled"`, the load did not happen and the database is unchanged. The report file then holds the redacted reason. A `SportsDataLoadLocked` error means another load is still running; wait for it and look again. On success, the report's `lines` give one line per season (games loaded, skipped and named). Note how long the season took, from the function's log or the invoke's wall time.
7. Load the other 22 seasons in one invocation (measured locally at 73–139 s for all 23 seasons). Write the event, then repeat step 5.
   ```powershell
   Set-Content -Encoding ascii -Path "$env:TEMP\load.json" -Value (@{ seasons = @(2003..2024 | ForEach-Object { '{0}-{1:D2}' -f $_, (($_ + 1) % 100) }) } | ConvertTo-Json -Compress)
   ```
8. Check the site. This prints the newest game.
   ```powershell
   curl.exe -s "https://fanwire.daviddems.com/api/events/games?limit=1"
   ```

The function is re-runnable. A season already loaded reports its games as "already present" and writes nothing again. A new dataset version is uploaded over the same keys (step 2) and loaded the same way: only games not yet stored are added, so step 4's event names just the seasons that gained games. The human's copy of the four files is `C:\data\nba`.
