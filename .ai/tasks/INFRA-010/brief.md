# INFRA-010: SportsDataLoad reads nba-scraper/, and the PC's permission set

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0047 decision 6: the scraper writes its own prefix, `nba-scraper/`, and
`SportsDataLoad` reads it when invoked with `"source": "scraper"`
(EVENTS-021). Today the load's one S3 grant is `s3:GetObject` on
`nba-eoin/*` (`infra/lib/app-stack.ts`, `sportsDataLoad()`, Sid
`ReadSportsDataset`). This unit adds the second prefix. It also carries the
human's manual steps for the PC's own credentials, which no CDK stack holds:
IAM Identity Center permission sets live in the organization's management
account.

## Order

Alongside EVENTS-021: no shared file, and the grant is harmless on its own.
Both must merge, and this one deploy (`deploy.yml`, the human's approval),
before EVENTS-022's go-live flag is set. Until then a `source=scraper` load
gets AccessDenied, and the PC never sends one in shadow mode.

## Design (settled here)

- **A separate statement, not a second resource on `ReadSportsDataset`.**
  Its own Sid is easy to read and to pin, and `ReadSportsDataset`'s existing
  test (single resource, not an array) keeps its meaning. Two existing tests
  change deliberately: the statement count (6 → 7) and the s3 action list,
  because `actionsForRole` (`infra/test/app-stack.test.ts:68`) flattens
  without deduplicating.
- **No ListBucket for the load.** It knows the five names, as today; a
  missing schedule file reads as 403 rather than 404 for it. That is already
  true on `nba-eoin/` and already handled (`load_handler._not_found` treats
  only 404s as absent). The scraper always uploads the schedule copy, so
  the case doesn't arise for `nba-scraper/`.
- **No wildcard beyond the object prefix.** `nba-scraper/*` matches the
  gate's `s3-object-arns` entry (`infra/test/iam-policy.test.ts`), like
  `nba-eoin/*`. No new entry.
- **The output.** `SportsDataLoad`'s name is generated, and the PC needs its
  ARN for `LOAD_FUNCTION_NAME` and for the permission set's policy. A
  `CfnOutput` saves a `list-functions` hunt. If the function is ever
  replaced, its ARN changes, and the permission set must be updated (say so
  in the PR).

## Manual steps for the PR body (the human, after the deploy)

Values first, each from one command in the workload account:

1. `aws cloudformation describe-stacks --stack-name Fanwire-Storage --query "Stacks[0].Outputs[?OutputKey=='SportsDataBucketName'].OutputValue" --output text`
2. `aws cloudformation describe-stacks --stack-name Fanwire-App --query "Stacks[0].Outputs[?OutputKey=='SportsDataLoadFunctionArn'].OutputValue" --output text`
3. `aws s3api get-bucket-encryption --bucket <bucket> --query "ServerSideEncryptionConfiguration.Rules[0].ApplyServerSideEncryptionByDefault.KMSMasterKeyID" --output text` (the Data CMK's ARN)

The permission set `FanwireResultsScraper`'s inline policy, saved by the
human as `C:\data\nba-results\FanwireResultsScraper.json` (outside the repo;
it names live ARNs), with the three values filled in:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {"Sid": "ReadWriteScraperFiles", "Effect": "Allow", "Action": ["s3:GetObject", "s3:PutObject"], "Resource": "arn:aws:s3:::<bucket>/nba-scraper/*"},
    {"Sid": "ReadScheduleFiles", "Effect": "Allow", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::<bucket>/nba-eoin/LeagueSchedule*"},
    {"Sid": "ListScraperPrefix", "Effect": "Allow", "Action": "s3:ListBucket", "Resource": "arn:aws:s3:::<bucket>", "Condition": {"StringLike": {"s3:prefix": "nba-scraper/*"}}},
    {"Sid": "UseSportsDataKey", "Effect": "Allow", "Action": ["kms:GenerateDataKey", "kms:Decrypt"], "Resource": "<cmk arn>"},
    {"Sid": "InvokeSportsDataLoad", "Effect": "Allow", "Action": "lambda:InvokeFunction", "Resource": "<load function arn>"}
  ]
}
```

That is brief 38's proposal exactly. Nothing else: no admin, no other prefix,
no secret. The CMK's key policy delegates to IAM
(`infra/lib/data-stack.ts`, `AccountRootDelegation`), so the inline policy
is enough. Then, from the management account's SSO admin profile (each one
line; the instance ARN from `aws sso-admin list-instances`):

4. `aws sso-admin create-permission-set --instance-arn <instance> --name FanwireResultsScraper --session-duration PT12H --description "Results scraper on the PC: nba-scraper/ files and the load invoke"`
5. `aws sso-admin put-inline-policy-to-permission-set --instance-arn <instance> --permission-set-arn <ps arn> --inline-policy file://C:/data/nba-results/FanwireResultsScraper.json`
6. `aws sso-admin create-account-assignment --instance-arn <instance> --target-id <workload account id> --target-type AWS_ACCOUNT --permission-set-arn <ps arn> --principal-type USER --principal-id <the human's user id>`
7. `aws configure sso --profile fanwire-results-scraper` (choose the workload account and `FanwireResultsScraper`, region `ca-central-1`)
8. `aws s3 ls s3://<bucket>/nba-scraper/ --profile fanwire-results-scraper` (empty, no error, proves the listing grant)

## Traps

- **The ListBucket prefix condition and HeadObject.** The PC's check decides
  absence by a listing (EVENTS-021), because a HeadObject on a missing key
  carries no `s3:prefix` and is answered 403. Step 8 proves the listing.
- **SSO sessions expire.** `PT12H` is the permission set's role session. The
  access-portal sign-in has its own lifetime. An unattended sweep fails with
  exit 4 until `aws sso login --profile fanwire-results-scraper`, and
  uploads on the next run (EVENTS-021).
- `npm test` in `infra/` runs many synths: `--maxWorkers=2`.
- Commit by role: tests `test_agent`, `infra/lib/` `code_agent`, docs
  `context_maintainer`.

## Director follow-ups

The permission set and its policy go in the PC runbook (a Standards part,
EVENTS-022's brief) and in `wiki/GeneralContext/` account inventory, once
created.
