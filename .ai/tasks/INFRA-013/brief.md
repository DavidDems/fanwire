# INFRA-013: the origin-verify authorizer reads its secret at load

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Brief 55's diagnosis (2026-12-18, ADR 0057 item 13). Every API call passes API Gateway's Lambda authorizer. After an idle spell its first call builds a boto3 client and calls Secrets Manager inside the handler, on 128 MB, which is about 1/14 of a vCPU. Over 30 days, 515 cold calls: Init Duration p50 329 ms, then the call itself p50 2,026 ms, p95 2,299 ms. The same function imports boto3 during init in about 0.3 s, so the work is far faster in the init phase. Each concurrent request on a cold page load gets its own cold authorizer.

## Notes

- Keep every security property: constant-time comparison, the secret only in Secrets Manager, the 5-minute cache, outside the VPC, and no new permission. A secret read that fails at load fails the init, and Lambda retries it on the next call; that is acceptable (the authorizer then denies, as an exception in the handler does today).
- The test reads the synthesized `ZipFile` string; don't move the code to an asset file in this unit.
- The cache TTL and memory size are the owner's options (cost or security trade-offs), not this unit's.
