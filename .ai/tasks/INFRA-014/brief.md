# INFRA-014: the Api function's setup at load

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Brief 55's diagnosis (2026-12-18). Over 30 days, the Api function's 574 cold starts had Init Duration p50 1,711 ms, then a first request of p50 1,618 ms (p95 2,174). A warm request takes about 130 ms. The first request builds everything lazily inside the handler at 512 MB: `get_settings` reads the database secret from Secrets Manager through the NAT instance, the engine opens its first connection, a signed-in call fetches Cognito's JWKS over the internet, and the boto3 clients are created. The init phase runs this kind of work much faster (the imports take about 1.2 s locally and 1.7 s in Lambda init). Concurrent requests on a cold page load each pay it.

## Notes

- Name it a warm-up, not a requirement: a failed step is logged and left to the lazy path, so a database outage at init cannot stop the container from answering the 503 it answers today.
- Reuse the existing `lru_cache` accessors; don't add a second cache or a global. The point is that the request path finds them built.
- `AWS_LAMBDA_FUNCTION_NAME` is set by the Lambda runtime in every function. Only `app.main` calls the warm-up, so the Migration and consumer handlers, which import other modules, are unaffected; a test pins that importing them does no warm-up.
- Never log the database URL or the secret; `Settings` hides inputs in errors, so keep that path.
