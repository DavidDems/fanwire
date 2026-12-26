# perf/: the local load test

A k6 load test of the site's main read and write paths. It reports P95 and P99
latency per endpoint. For the `load` profile it fails when either one regresses
past a set percentage against **the previous `load` run on the same machine**. It runs entirely locally and
generates no AWS or Cognito traffic. Unit PERF-001.

## What it measures, and what it does not

It measures the application and database code paths: slow queries, N+1s, missing
indexes and serialisation. It runs uvicorn against its own Postgres, seeded with
synthetic data.

It does **not** measure production latency. There is no API Gateway, no Lambda
cold start, no CloudFront and no network hop to RDS. So it is a **local
regression gate, not a production SLO**. A number from it is only ever compared
with an earlier number from the same machine, and never with a production
target. It does not test the deployed site or frontend rendering.

## Run it

From the repository root, with Docker running:

```powershell
powershell -File perf/run.ps1 -Profile smoke
```

`-Profile` takes `smoke`, `load` or `stress`. The optional `-MaxRegression <percent>`
sets the regression limit for `load` (default 20). The script works in Windows PowerShell
5.1 and in pwsh 7.

`run.ps1` does these steps in order:

1. It mints 300 ID tokens and their JWKS into `perf/results/` with
   `backend/scripts/mint_perf_tokens.py`. It generates a fresh RSA key each run,
   and the private key is never written down.
2. It brings up `postgres-perf` and `backend-perf` (the compose `perf` profile)
   and waits for `/health`. `backend-perf` serves on host port
   `${BACKEND_PERF_PORT:-8002}`.
3. It seeds the database with `backend/scripts/seed_perf.py`: 300 users, 30
   teams, 600 games, 20,500 posts, plus follows, likes and game mentions. It also
   adds a current season: 60 finished games in the last 30 days, 40 scheduled games
   in the next 7 days and, for each user, 20 to 40 settled picks and 5 open ones.
4. It runs `fanwire.js` in the compose `k6` service.
5. For `load` only, it compares the run with the baseline using
   `backend/scripts/perf_compare.py`. For `smoke` and `stress` it prints that the
   comparison is skipped, and k6's exit code alone decides the result.
6. It always runs the teardown, even on failure.

It exits non-zero when a k6 threshold fails, when a `load` endpoint regresses,
or when any step fails.

### Profiles

| Profile  | Shape                                                        | Judged by |
|----------|--------------------------------------------------------------|-----------|
| `smoke`  | 1 VU for 1 minute: checks every path works                   | k6 thresholds and error rate |
| `load`   | 20 VUs, steady, for 3 minutes: the one to compare before a deploy | k6 thresholds and the baseline comparison |
| `stress` | ramps 0 → 150 VUs over 4.5 minutes, aborted once `http_req_failed` crosses 1% | k6 thresholds |

Only `load` is compared with a baseline. `smoke` gives about 50 samples per
endpoint, so its p99 is roughly the single slowest request and any hiccup reads
as a regression. `stress` aborts, so its duration varies from run to run.

### Where it is required

- **Before a production deploy, `load`.** A PR that touches `backend/app/` records
  a local `load` run in the PR template (`.github/pull_request_template.md`): the
  PASS/FAIL line and the comparison table. This is the real gate.
- **In CI, `smoke`, advisory.** The `perf-advisory` job in `test-agent.yml` runs
  `smoke` on pull requests that touch `backend/app/`. A shared runner's timing is
  noisy and it has no baseline, so k6's thresholds alone judge it. It is outside
  `gate` and `continue-on-error`, so it never blocks a merge.

## How virtual users sign in

The backend accepts tokens signed by the local key only when `ENVIRONMENT` is
exactly `perf` and `PERF_JWKS_PATH` is set. `app.settings.Settings` refuses
`PERF_JWKS_PATH` anywhere else, and `infra/test/perf-env.test.ts` proves that no
deployed Lambda sets either variable. Every check the Cognito verifier makes
still applies: RS256 only, the required claims, `token_use` `id`, and the perf
issuer and audience. VU *n* uses token *(n-1) mod 300*, so it is
`perf-user-<((n-1) mod 300) + 1>`.

## Scenarios

Each iteration runs one scenario. The scenarios are weighted like real use:
mostly reads, with a small share of posting. Every request is tagged with its
`endpoint`.

| `endpoint`        | Request                     | Weight |
|-------------------|-----------------------------|--------|
| `feed`            | `GET /feed` (signed in)     | 8      |
| `records`         | `GET /events/records` (public catalog) | 1 |
| `game`            | `GET /events/games/{id}`    | 4      |
| `profile`         | `GET /users/{id}`           | 3      |
| `search_posts`    | `GET /search/posts?q=`      | 2      |
| `search_accounts` | `GET /search/accounts?q=`   | 1      |
| `post_create`     | `POST /posts`               | 2      |

Post text is unique per VU and iteration and contains no link, because the
duplicate-content check and the spam scorer would refuse it otherwise. `setup()`
finds the game ids and user ids from the API instead of hardcoding them. It then
warms the backend up with ten rounds of every scenario. Those requests are tagged
`warmup`, so they stay out of every endpoint's numbers. Iterations are 0.1 s
apart: the test measures latency under concurrency rather than a person's
reading time, and more samples make each endpoint's P95/P99 steadier.

Each endpoint has its own thresholds: p(95) under 500 ms, p(99) under 1000 ms,
and at least one request. The whole run must also keep `http_req_failed` under
1%. These limits are deliberately generous, because the real gate is the `load`
comparison.

## Tracing a run

A traced run records what each backend request spent its time on: the request
itself, FastAPI's own steps, the wait for a database connection (`db.connect`)
and every SQL statement (`db.query`). `backend/app/perf_tracing.py` does it.

Two variables switch it on, and both are needed:

- `ENVIRONMENT` must be exactly `perf`. `backend-perf` always sets it.
- `PERF_TRACE_DIR` is the directory the traces go to. It must already exist.

With `PERF_TRACE_DIR` unset or empty, nothing is traced. With it set and any
other `ENVIRONMENT`, the backend refuses to start.

`docker-compose.yml` passes `PERF_TRACE_DIR` through to `backend-perf` and mounts
`./perf/results/traces` at `/var/task/perf-traces`. So set it to that path before
the run, and clear it afterwards:

```powershell
$env:PERF_TRACE_DIR = "/var/task/perf-traces"; powershell -File perf/run.ps1 -Profile smoke; Remove-Item Env:PERF_TRACE_DIR
```

Tracing adds work to every request, so do not compare a traced run's latency
with an untraced one.

Most of that work is the file write when the directory is a Docker Desktop mount
on Windows. A directory inside the container, such as `/tmp`, costs far less, but
its files go when the container does, so copy them out first.

Each backend process appends to its own file, `spans-<pid>.jsonl`, and writes a
span as soon as it finishes. If a write fails, the process logs one warning and
keeps serving requests. A line is one JSON object with these keys:

| Key | Value |
|-----|-------|
| `trace_id` | the request's trace, taken from its `traceparent` header if it has one |
| `span_id` | this span |
| `parent_id` | the span it ran under, or `null` |
| `name` | for example `GET /events/games/{game_id}`, `fastapi.endpoint` or `db.query` |
| `clock` | always `backend` |
| `start_ns`, `end_ns` | nanoseconds since 1970, on the backend's clock |
| `status` | `ok` or `error` |
| `attributes` | only the ones listed below |

These are the only attributes written:

- `http.request.method`
- `http.route`: the template, such as `/users/{user_id}`
- `http.response.status_code`
- `code.function.name`
- `error.type`: the exception's class name
- `db.query.text`: the statement with every string and number replaced by `?`,
  comments removed, and an `IN` list of values shortened to `in (...)`
- `db.query.fingerprint`: the first 16 hex characters of that text's SHA-256, the
  same for one statement whatever its values
- `db.response.rows`: the row count, when the driver reports one

Never recorded: the path with its ids, the query string, headers, cookies, the
request or response body, statement parameters, exception messages and span
events.

## Results and the baseline

Everything is written to `perf/results/`, which is git-ignored:

- `summary-<profile>.json` is the k6 `handleSummary` output of the latest run.
  k6 writes it even when a threshold fails.
- `baseline-load.json` is the `load` run the next one is compared against.
  **The first passing `load` run becomes the baseline.** A failed run never
  becomes a baseline. Later runs never overwrite the baseline. `smoke` and
  `stress` have no baseline and never write one.
  - To re-baseline, for example after a deliberate change or on new hardware,
    delete the file and run again.
- `tokens.json` and `jwks.json` come from the latest mint.

A `load` baseline stored before 2026-12-26 is stale: `postgres-perf` has since
preloaded `pg_stat_statements` and turned on `track_io_timing`, and predictions
are now on. Do not delete it until a `load` run passes. On 2026-12-26 `main`
failed the feed's own threshold (p95 701 ms against 500, one run), and a failed
run stores no baseline. Once one passes, delete the file and run `load` again.

The baseline is per machine. That is the point, because the gate compares the
same hardware. A baseline copied from another machine means
nothing.

The comparison fails when any endpoint's p95 or p99 is more than
`-MaxRegression` percent slower than the baseline. It also fails when an
endpoint in the baseline is missing from the run. An endpoint that is new in the
run passes, and is reported as new. Local runs are noisy, so run `load` on a
quiet machine.

## Reading a trace

`perf/analysis/` turns span files into trace trees, a critical path and statistics.
It needs only Python 3.12 or later. A span file holds one JSON object per line, with
exactly these keys:

| Key                   | Value                                                  |
|-----------------------|--------------------------------------------------------|
| `trace_id`, `span_id` | text; a span id is unique within its trace             |
| `parent_id`           | the parent's span id, or null for the trace's one root |
| `name`                | text                                                   |
| `clock`               | which clock took the times: `runner` or `backend`      |
| `start_ns`, `end_ns`  | integer nanoseconds on that clock                      |
| `status`              | `ok` or `error`                                        |
| `attributes`          | an object; `db.query.fingerprint` marks a statement    |

- **Exclusive** time is a span's duration minus the time its children cover.
  Children that overlap are subtracted once, and only the part inside the span counts.
- The **critical path** names one span for every moment of the root: the running
  child that finished last, then that child's own child, and so on. Its segments add
  up to exactly the root's duration.
- **Unaccounted** is the root's time that no child covers. It is never added to a named span.
- **Estimated** marks a position, not a duration. The browser and the backend run on
  different clocks, so where a backend span sits inside a browser request is unknown.
  It is drawn in the middle of its parent, and the spans below it move with it. Its
  duration is measured.
- **Uncorrelated** spans have no place in the tree: the parent was never recorded, or
  the span is longer than a parent on another clock. Everything below such a span is
  uncorrelated too. They are listed and left out of every total.

Percentiles use the nearest rank: the p-th percentile of *n* sorted samples is sample
number ceil(p × n / 100), so it is always a real trace's duration. Below 20 samples
p95 is null, because it would just be the slowest sample; the reason is given beside it.
`typical` names the median trace, and `slow` the p95 trace, or the slowest one below 20
samples. Read component times from those two traces. Never add up percentiles of
components: the sum describes no request that happened.

## Reports, comparisons and budgets

Three commands read a run directory, which holds `run.json` and `spans.jsonl`. Run them
from the repository root. They need no install, and none of them changes the run.

```powershell
python -m perf.report perf/results/runs/<run> --out perf/results/report
python -m perf.compare perf/results/runs/<base run> perf/results/runs/<head run>
python -m perf.check perf/results/runs/<run> --budgets perf/budgets.json
```

| Command | Result | Exit code 1 |
|---------|--------|-------------|
| `report` | `summary.md` (start here), `bottlenecks.json` and one `waterfall-<scenario>.txt` per scenario | never |
| `compare` | one line per value: scenario, route, base, head and change | the runs measured different things: another scenario file, iteration count, seeded database or instrumentation version |
| `check` | one line per problem | a count is over its `hard` budget, or something budgeted is missing from the run |

Exit code 2 always means that a file or the call itself is not valid.

- **Counts** (`statements`, `response_bytes`, `js_bytes`) are judged by the largest sample.
  A `hard` budget also fails when a sample did not report the value.
- **Timings** (`duration_ms`) are judged by the median and can only warn. `compare` says
  `within noise` when the head's median lies between the fastest and the slowest base sample.
- `perf/budgets.schema.json` describes the budgets file. `report` takes only the weights
  from it, and uses weight 1 for a scenario that is not in it.

`python -m perf.check --shrunk <base repo dir> <head repo dir>` compares the scenarios and
budgets of two checkouts. It exits 1 and names each case in which the head measures less or
allows more than the base.

### Reading a bottleneck

An entry of `bottlenecks.json` is also a row of the first ranking in `summary.md`:

| Key | Meaning |
|-----|---------|
| `id` | the same in every run for the same scenario, component, route and statement |
| `component` | `statement`, `connection`, `handler`, `framework`, `network`, and `browser` or `runner` for the time outside every request |
| `route`, `fingerprint` | the request's route template, and the statement's `db.query.fingerprint`; null where they do not apply |
| `critical_path_ms` | how long the typical iteration was waiting for exactly this |
| `weight`, `score` | the scenario's weight in `perf/budgets.json`, and the time multiplied by it |
| `trace_ids` | the traces the time was read from; the scenario's waterfall draws the same one |

Start with the highest score, find it in the waterfall, and check the statement counts for
the route. The ranking says where the time went. It is not a prediction of what a fix gains.

A value's `kind` says how far to trust it: `measured`, `derived` (calculated from measured
values), `estimated` (depends on where a backend step is placed inside its request),
`uninstrumented` (nothing recorded it) or `uncorrelated` (recorded, but it fits nowhere).

To keep an opinion about a bottleneck, add its id and a text to `perf/annotations.json`, for
example `{"<id>": "Probably the missing index"}`. The report shows it under a heading that
calls it opinion. It changes no score and no order.
