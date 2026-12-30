---
type: runbook
---

# Production performance evidence from AWS

How to read what production already records about its own speed, and the optional changes that would record more. Local traces ([ADR 0061](../Decisions/0061-performance-measurement-infrastructure.md), `perf/README.md`) cannot show CloudFront, API Gateway, Lambda cold starts or RDS latency. This is where that evidence comes from.

Read [deploy-traps](deploy-traps.md) first. Never load test production from this runbook.

## Part A: read-only

Every command in this part only reads. None interrupts the service, none needs a rollback, and none returns a request body, token or user text. Access log lines from before ADR 0062 hold caller IP addresses, so keep outputs in `$env:TEMP` and paste only the numbers. Run them in one PowerShell window, in order: later steps use variables set in step 2.

**Permissions:** `cloudformation:DescribeStackResources`, `logs:StartQuery`, `logs:GetQueryResults`, `cloudwatch:GetMetricStatistics`, `rds:DescribeDBInstances`, `lambda:GetFunctionConfiguration`. AWS's managed `ReadOnlyAccess` covers them; the account's current SSO permission set is wider than that.

**Cost:** Logs Insights charges USD 0.0055 per GB scanned in `ca-central-1`; seven days of this app's logs is far below 1 GB. The other calls fall in CloudWatch's free request allowance.

1. **Sign in**, then check the account. Success: `294321867941`.
   ```powershell
   aws sso login --profile fanwire-workload
   ```
   ```powershell
   aws sts get-caller-identity --profile fanwire-workload --region ca-central-1 --query Account --output text
   ```
2. **Find the names** CloudFormation generated. Success: each line prints one name, not `None`.
   ```powershell
   $apiLog = aws cloudformation describe-stack-resources --profile fanwire-workload --region ca-central-1 --stack-name Fanwire-App --query "StackResources[?ResourceType=='AWS::Logs::LogGroup' && starts_with(LogicalResourceId,'ApiLogGroup')].PhysicalResourceId | [0]" --output text; $apiLog
   ```
   ```powershell
   $authLog = aws cloudformation describe-stack-resources --profile fanwire-workload --region ca-central-1 --stack-name Fanwire-App --query "StackResources[?ResourceType=='AWS::Logs::LogGroup' && starts_with(LogicalResourceId,'OriginVerifyLogGroup')].PhysicalResourceId | [0]" --output text; $authLog
   ```
   ```powershell
   $apiId = aws cloudformation describe-stack-resources --profile fanwire-workload --region ca-central-1 --stack-name Fanwire-App --query "StackResources[?ResourceType=='AWS::ApiGatewayV2::Api' && starts_with(LogicalResourceId,'HttpApi')].PhysicalResourceId | [0]" --output text; $apiId
   ```
   ```powershell
   $apiFn = aws cloudformation describe-stack-resources --profile fanwire-workload --region ca-central-1 --stack-name Fanwire-App --query "StackResources[?ResourceType=='AWS::Lambda::Function' && starts_with(LogicalResourceId,'Api')].PhysicalResourceId | [0]" --output text; $apiFn
   ```
   ```powershell
   $dbId = aws cloudformation describe-stack-resources --profile fanwire-workload --region ca-central-1 --stack-name Fanwire-Data --query "StackResources[?ResourceType=='AWS::RDS::DBInstance' && starts_with(LogicalResourceId,'Postgres')].PhysicalResourceId | [0]" --output text; $dbId
   ```
3. **Lambda duration, cold starts and memory**, last seven days. `cold` is the number of invocations that started a new container; `initP50` is that start's cost, which the caller waits for on top of the duration. The keep-warm call every five minutes is counted too, so `cold` over `calls` is not the visitors' share. An empty `results` with `status` `Running` means wait and repeat the second half with the same `$q`.
   ```powershell
   $q = aws logs start-query --profile fanwire-workload --region ca-central-1 --log-group-name $apiLog --start-time ([DateTimeOffset]::UtcNow.AddDays(-7).ToUnixTimeSeconds()) --end-time ([DateTimeOffset]::UtcNow.ToUnixTimeSeconds()) --query-string "filter @type = 'REPORT' | stats count(*) as calls, count(@initDuration) as cold, pct(@duration,50) as p50, pct(@duration,95) as p95, pct(@duration,99) as p99, pct(@initDuration,50) as initP50, max(@maxMemoryUsed/1000/1000) as maxMB" --query queryId --output text; Start-Sleep -Seconds 10; aws logs get-query-results --profile fanwire-workload --region ca-central-1 --query-id $q --output json | Out-File -Encoding utf8 "$env:TEMP\perf-api.json"; Get-Content "$env:TEMP\perf-api.json"
   ```
4. **The same for the origin-verify authorizer**, which runs before the Api on an uncached call.
   ```powershell
   $q = aws logs start-query --profile fanwire-workload --region ca-central-1 --log-group-name $authLog --start-time ([DateTimeOffset]::UtcNow.AddDays(-7).ToUnixTimeSeconds()) --end-time ([DateTimeOffset]::UtcNow.ToUnixTimeSeconds()) --query-string "filter @type = 'REPORT' | stats count(*) as calls, count(@initDuration) as cold, pct(@duration,50) as p50, pct(@duration,95) as p95, pct(@initDuration,50) as initP50" --query queryId --output text; Start-Sleep -Seconds 10; aws logs get-query-results --profile fanwire-workload --region ca-central-1 --query-id $q --output json | Out-File -Encoding utf8 "$env:TEMP\perf-auth.json"; Get-Content "$env:TEMP\perf-auth.json"
   ```
5. **API Gateway's own share.** `Latency` is the whole call and `IntegrationLatency` is the part spent waiting for Lambda. Do not subtract one percentile from the other: compare the two averages instead.
   ```powershell
   aws cloudwatch get-metric-statistics --profile fanwire-workload --region ca-central-1 --namespace AWS/ApiGateway --metric-name Latency --dimensions "Name=ApiId,Value=$apiId" --start-time (Get-Date).ToUniversalTime().AddDays(-7).ToString('yyyy-MM-ddTHH:mm:ssZ') --end-time (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') --period 86400 --statistics Average --query "sort_by(Datapoints,&Timestamp)" --output json
   ```
   ```powershell
   aws cloudwatch get-metric-statistics --profile fanwire-workload --region ca-central-1 --namespace AWS/ApiGateway --metric-name Latency --dimensions "Name=ApiId,Value=$apiId" --start-time (Get-Date).ToUniversalTime().AddDays(-7).ToString('yyyy-MM-ddTHH:mm:ssZ') --end-time (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') --period 86400 --extended-statistics p50 p95 p99 --query "sort_by(Datapoints,&Timestamp)" --output json
   ```
   ```powershell
   aws cloudwatch get-metric-statistics --profile fanwire-workload --region ca-central-1 --namespace AWS/ApiGateway --metric-name IntegrationLatency --dimensions "Name=ApiId,Value=$apiId" --start-time (Get-Date).ToUniversalTime().AddDays(-7).ToString('yyyy-MM-ddTHH:mm:ssZ') --end-time (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') --period 86400 --statistics Average --query "sort_by(Datapoints,&Timestamp)" --output json
   ```
   ```powershell
   aws cloudwatch get-metric-statistics --profile fanwire-workload --region ca-central-1 --namespace AWS/ApiGateway --metric-name IntegrationLatency --dimensions "Name=ApiId,Value=$apiId" --start-time (Get-Date).ToUniversalTime().AddDays(-7).ToString('yyyy-MM-ddTHH:mm:ssZ') --end-time (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') --period 86400 --extended-statistics p50 p95 p99 --query "sort_by(Datapoints,&Timestamp)" --output json
   ```
6. **The database.** High CPU, a falling credit balance (a `t4g` instance slows down at zero) or read latency above a few milliseconds each point at RDS and not at the code.
   ```powershell
   aws cloudwatch get-metric-statistics --profile fanwire-workload --region ca-central-1 --namespace AWS/RDS --metric-name CPUUtilization --dimensions "Name=DBInstanceIdentifier,Value=$dbId" --start-time (Get-Date).ToUniversalTime().AddDays(-7).ToString('yyyy-MM-ddTHH:mm:ssZ') --end-time (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') --period 86400 --statistics Average Maximum --query "sort_by(Datapoints,&Timestamp)" --output json
   ```
   ```powershell
   aws cloudwatch get-metric-statistics --profile fanwire-workload --region ca-central-1 --namespace AWS/RDS --metric-name CPUCreditBalance --dimensions "Name=DBInstanceIdentifier,Value=$dbId" --start-time (Get-Date).ToUniversalTime().AddDays(-7).ToString('yyyy-MM-ddTHH:mm:ssZ') --end-time (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') --period 86400 --statistics Minimum --query "sort_by(Datapoints,&Timestamp)" --output json
   ```
   ```powershell
   aws cloudwatch get-metric-statistics --profile fanwire-workload --region ca-central-1 --namespace AWS/RDS --metric-name ReadLatency --dimensions "Name=DBInstanceIdentifier,Value=$dbId" --start-time (Get-Date).ToUniversalTime().AddDays(-7).ToString('yyyy-MM-ddTHH:mm:ssZ') --end-time (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') --period 86400 --statistics Average Maximum --query "sort_by(Datapoints,&Timestamp)" --output json
   ```
   ```powershell
   aws cloudwatch get-metric-statistics --profile fanwire-workload --region ca-central-1 --namespace AWS/RDS --metric-name DatabaseConnections --dimensions "Name=DBInstanceIdentifier,Value=$dbId" --start-time (Get-Date).ToUniversalTime().AddDays(-7).ToString('yyyy-MM-ddTHH:mm:ssZ') --end-time (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ') --period 86400 --statistics Maximum --query "sort_by(Datapoints,&Timestamp)" --output json
   ```
7. **The slowest requests by route**, last day ([ADR 0062](../Decisions/0062-one-warm-server-and-a-request-log.md)). `total` is the gateway's whole time, `lambda` includes a container's start, `app` is the app's own work: a large `lambda` with a small `app` is a cold start.
   ```powershell
   $access = aws cloudformation describe-stack-resources --profile fanwire-workload --region ca-central-1 --stack-name Fanwire-App --query "StackResources[?ResourceType=='AWS::Logs::LogGroup' && starts_with(LogicalResourceId,'HttpApiAccessLogs')].PhysicalResourceId | [0]" --output text; $q = aws logs start-query --profile fanwire-workload --region ca-central-1 --log-group-names $apiLog $access --start-time ([DateTimeOffset]::UtcNow.AddDays(-1).ToUnixTimeSeconds()) --end-time ([DateTimeOffset]::UtcNow.ToUnixTimeSeconds()) --query-string "filter ispresent(request_id) | stats max(route) as path, max(app_ms) as app, max(lambda_ms) as lambda, max(total_ms) as total by request_id | sort total desc | limit 25" --query queryId --output text; Start-Sleep -Seconds 10; aws logs get-query-results --profile fanwire-workload --region ca-central-1 --query-id $q --output json
   ```
8. **What is switched on.** Expected today: `PassThrough`, then `False`.
   ```powershell
   aws lambda get-function-configuration --profile fanwire-workload --region ca-central-1 --function-name $apiFn --query TracingConfig.Mode --output text
   ```
   ```powershell
   aws rds describe-db-instances --profile fanwire-workload --region ca-central-1 --db-instance-identifier $dbId --query "DBInstances[0].PerformanceInsightsEnabled" --output text
   ```

Record the numbers, the dates and the deployed revision (`/api/health/version`) in the performance brief. A percentile over few calls means little, so record `calls` too.

## Part B: optional changes

B2 was made with [ADR 0062](../Decisions/0062-one-warm-server-and-a-request-log.md), with the route from the app because `routeKey` is always `$default`; it is step 7 and left out here. The others are not made. Each needs the human's yes, then an ordinary pull request to `infra/` and the reviewed deploy. Do not use a mutating CLI command: it would show up as stack drift.

| | B1. RDS query metrics | B3. X-Ray on the Api function |
|---|---|---|
| Purpose | Which production statements take the time | Lambda's own phases per request |
| Resource | `infra/lib/data-stack.ts`, `enablePerformanceInsights: true` with the default 7-day retention | `tracing: ACTIVE` on `Api` |
| Interruption | None: AWS documents no downtime, reboot or failover | None expected; a configuration update replaces warm containers |
| IAM | None at run time. Before deploying, check that the CloudFormation role and any KMS key choice are allowed | `xray:PutTraceSegments` and `xray:PutTelemetryRecords` on the function role **and** in the permissions boundary |
| Security | Statement text is stored by AWS; readers need `pi:*` read rights | New data leaves the function; the statement text must stay out |
| Cost per month | 0: seven days and one million API calls are included. Longer retention is USD 0.002205 per vCPU-hour, about USD 3.22 for this 2-vCPU instance | Free to 100,000 stored traces, then USD 5 per million. Sampling is fixed at 1 per second plus 5 % |
| Verify | Step 8 prints `True`; top SQL appears in the console | Traces appear in the console |
| Rollback | Revert the pull request | Revert the pull request |
| Advice | **Worth doing first** | Not now: HTTP APIs do not support X-Ray, so a trace starts at Lambda, and steps 3 to 6 already answer most of it |

## Keeping the cost bounded

- **Hard limits:** log retention of one month on the Api, authorizer and access logs (`infra/lib/app-stack.ts`), and API Gateway's throttle of 50 requests a second.
- **Alerts only:** the USD 20 monthly budget emails at 80 % and 100 %. It stops nothing.
- Delete the files under `$env:TEMP` that start with `perf-` when you finish.

## Sources

Prices: AWS's public price list for `ca-central-1` (`AmazonCloudWatch`, `AWSXRay`). [Database Insights engines](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_DatabaseInsights.Engines.html) (RDS for PostgreSQL excludes no instance class), [enabling](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PerfInsights.Enabling.html) and [retention](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/USER_PerfInsights.Overview.cost.html). [HTTP APIs against REST APIs](https://docs.aws.amazon.com/apigateway/latest/developerguide/http-api-vs-rest.html). [Lambda and X-Ray](https://docs.aws.amazon.com/lambda/latest/dg/services-xray.html).
