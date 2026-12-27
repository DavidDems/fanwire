# perf/: the local load test

A k6 load test of the site's main read and write paths. It reports P95 and P99
latency per endpoint. For the `load` profile it fails when either one regresses
past a set percentage against **the previous `load` run on the same machine**. It runs entirely locally and
generates no AWS or Cognito traffic. Unit PERF-001.

The load test finds what is slow. To see why, [measure a scenario](#measuring-a-scenario)
with `perf/measure.ps1`, on the same local stack.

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

`perf/measure.ps1` (below) switches it on, copies the spans into its evidence and
joins them to its own. `perf/run.ps1` leaves it off, so k6 measures the untraced
app: tracing adds work to every request, so never compare a traced run's latency
with an untraced one.

Two variables switch it on, and both are needed:

- `ENVIRONMENT` must be exactly `perf`. `backend-perf` always sets it.
- `PERF_TRACE_DIR` is the directory in the container that the traces go to. It must
  already exist. `measure.ps1` uses `/tmp`: on a Docker Desktop mount on Windows the
  file writes alone would add 10 to 20 ms to a request with many statements.

With `PERF_TRACE_DIR` unset or empty, nothing is traced. With it set and any
other `ENVIRONMENT`, the backend refuses to start.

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
- `runs/` holds the evidence of `measure.ps1`, and `bundle/` its latest frontend build.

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

## Measuring a scenario

`run.ps1` says that an endpoint is slow. `measure.ps1` shows why: it runs a
scenario, through the API or in a real Chrome, and records every request, backend
span and SQL statement of it.

```powershell
powershell -File perf/measure.ps1
```

It needs Docker and Node 22, and Chrome for browser scenarios.

| Parameter            | Meaning                                                             |
|----------------------|---------------------------------------------------------------------|
| `-Scenario <id,...>` | the scenarios to run (default: all)                                 |
| `-Iterations <n>`    | overrides the number of iterations in every file                    |
| `-Seasons <n>`       | seasons of synthetic games and box scores to seed (default 5)       |
| `-ScenarioDir <dir>` | where the scenario files are (default `perf/scenarios`)             |
| `-Out <dir>`         | the directory to create for the evidence; it must not exist yet     |

It checks the scenario files, starts the same stack as `run.ps1` with tracing on,
seeds and analyses the database, runs the scenarios one after the other, writes the evidence and removes
the stack again, even after a failure. For browser scenarios it first builds the
production frontend into `perf/results/bundle/` and serves it with Vite's preview
server. If `frontend/node_modules` is missing, it runs `npm ci` there.

It exits non-zero when a step fails, an iteration does not complete within 30 s, a
route in `expect_routes` was not requested or has no backend span, a page asks for a
host other than this machine, or the backend could not write its spans. The evidence
of a failed scenario is still written, and each problem is printed with the
scenario's name.

### The evidence

Each run creates one directory, `perf/results/runs/<UTC time>-<commit>/`, and never
writes into an existing one:

- `spans.jsonl`: the runner's and the backend's spans ([Reading a trace](#reading-a-trace)).
- `run.json`:

| Key          | Value |
|--------------|-------|
| `schema`     | 1 |
| `meta`       | commit, dirty tree, start time, machine, images, Postgres version, uvicorn workers, seeded row counts and instrumentation version. A value that could not be read is null, with the reason under `unavailable`. |
| `scenarios`  | what ran, with the SHA-256 of each file |
| `samples`    | one per iteration: `completed`, `duration_ms`, `trace_id`, `requests` and, in a browser, `page` |
| `statements` | per scenario, from `pg_stat_statements`: the normalised text, calls, total and mean time, and rows. Counted from the end of the warm-up to the end of the scenario. |

- **An incomplete sample** has `completed: false`, and its duration is the time until
  it gave up. Leave it out of every timing.
- **A request** has a route template and never a URL. `unmatched` is an API request that
  fits no template in `backend/openapi.json`. In a browser, anything outside `/api/` is
  one of the page's own files and is named by its type, such as `static:document`,
  `static:script` or `static:font`. `measured: false` marks a request from before the
  measurement, which has a trace of its own. Leave those out of every total.
  `response_bytes` is the decoded body, and null when it did not arrive whole.
- **`page`** has the first byte, first and largest contentful paint, layout shift
  (CLS), long-task time, and JavaScript and total bytes. The bytes are the measured
  requests' network bytes, headers included, so a file from the browser cache counts 0.
  A metric that the browser did not report is null, and so are the three load metrics
  when the measurement did not include a page load.

No token, request or response body, or URL is written.

### Adding a scenario

A scenario is one JSON file in `perf/scenarios/`, named after its `id`. Every key is
required, and an unknown one is refused; `perf/scenarios.schema.json` describes them.
For example, `perf/scenarios/search-from-game.json`:

```json
{
  "id": "search-from-game",
  "version": 1,
  "title": "Search for posts, coming from a game",
  "kind": "browser",
  "auth": "user",
  "cache": "warm",
  "network": "none",
  "vars": {
    "game_id": { "path": "/api/events/games?limit=1", "value": "0.id" }
  },
  "steps": [
    { "goto": "/games/{game_id}" },
    { "wait": { "route": "/events/games/{game_id}", "min_count": 1 } },
    { "goto": "/search?q=dunk", "measure": true }
  ],
  "complete_when": { "selector": "main article", "min_count": 1 },
  "expect_routes": ["/search/posts"],
  "iterations": 20,
  "warmup": 2
}
```

- `kind` is `browser`, or `api` for requests sent by the runner itself.
- `auth` is `guest`, or `user` for `perf-user-1`.
- `cache`: `cold` starts every iteration with an empty browser cache. `warm` keeps one
  cache for the whole scenario, so give it at least one `warmup` iteration.
- `network`: `slow-mobile` is 1.6 Mbit/s down, 750 kbit/s up and 150 ms latency.
- `vars` are read once, each from the JSON answer of a GET that is not measured. In a
  browser scenario the path starts with `/api`. `{name}` then stands for the value in
  any path, selector, text or body, and `{unique}` for a text that never repeats.
- `steps` in a browser are `goto` (a path), `click` (a selector), `type` (`selector`
  and `text`), `scroll-end` (`true`) and `wait`. In an `api` scenario they are `request`
  (`method`, `path`, `status` and an optional JSON `body`) and `wait`. Selectors are CSS.
- `measure: true` marks the step that starts the measurement. Without it, the first
  step does.
- `complete_when`, and `wait`, is a number of visible elements (`selector`) or of
  finished responses with a status below 400 (`route`, a template). Responses are
  counted from the start of the measurement. The measurement ends when all steps are
  done and `complete_when` holds. Choose something that is not on the page before the
  measured step.
- Let the requests of earlier steps finish, with a `wait`, before a measured `goto`: a
  page that is left cuts its requests off, and the backend may still be busy with them.
- `expect_routes` are the templates that the scenario must request.
- Raise `version` when you change a file: runs of different versions are not comparable.

An `api` scenario has `cache` `warm` and `network` `none`, and its step looks like this:

```json
{ "request": { "method": "GET", "path": "/feed?limit=20", "status": 200 } }
```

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

### The budgets in this repository

`perf/budgets.json` covers the 20 scenarios in `perf/scenarios/`. Its numbers come from
three measured runs of 2026-12-26 (Windows, Docker Desktop):

- `statements`, `hard`: the largest number that any request of the route ran. The feed's
  order is random, so `/feed` has the most that a page of the seeded posts can need: 7 for a
  guest and 15 signed in, 2 more when the page has a repost or a reply, and 1 more when the
  viewer reposted one of its posts. One query per post would add at least 4.
- Only routes that every iteration requested have a budget: a budgeted route that is missing
  from a run fails it.
- `js_bytes`, `hard`: 3% above the measured value, on the three scenarios that start with an
  empty cache. A feature that needs more JavaScript raises the number in its own pull request,
  where a reviewer sees it.
- `response_bytes`, `warn`: 10% above the largest answer, for answers from 1,000 bytes up.
- No `duration_ms` yet: a limit needs a history from one kind of computer, which the runs on
  `main` now collect.

The weights are how the repository's owner sees people use the app (2026-12-26), not a
measurement: 10 for opening home, the schedule and making picks, 5 for the stats tables and
the rankings, and 1 for posts, threads, likes and search. Pages nobody named, such as one
game or one player, have 3. Expect posting to grow, and correct the weights when it does.

### In CI

| When | What | Can it block? |
|------|------|---------------|
| A pull request that touches the app, `perf/` or the stack | `perf-counts` in `test-agent.yml`: measures the change, checks the budgets, then measures the base and compares | Yes, on a `hard` budget or a missing measurement. The comparison never does |
| The same pull request | `--shrunk` against the base | Only on an `agent/*` branch. Elsewhere it warns, for the reviewer |
| A push to `main`, weekly, or by hand | `perf-publish.yml`: measures `main` and adds the report to the `perf-data` branch | No |
| A pull request that touches the backend or `perf/` | `cold-start` job: loads the Lambda image as a cold start does | On uncompiled app files or over 1,100 modules; never on time |
| Daily | `perf-publish.yml` `publish-live`: times the live site's first call and the next two | No |

The evidence of a pull request is an artifact for 14 days. `perf-data` keeps the last 100
runs without their spans, and `latest/` is the newest. Runner computers differ from yours and
from each other, so compare timings only within one job.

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

## Timing the tests

Every run of the two test containers, here and in CI, also writes how long each test file took
and in which phase, to `perf/results/suites/backend.json` or `frontend.json`. `perf/suites/`
holds the pytest plugin and the vitest reporter that `docker-compose.yml` loads for it. They
only observe: a timing that cannot be written never changes a suite's result.

```powershell
python -m perf.suite_report perf/results/suites/backend.json --out perf/results/suite-report
```

`summary.md` there has the total, the time per phase, and the slowest files and tests. Add
`--against <an earlier suites.json>` for a before and after.

- Backend phases: `setup` and `teardown` are fixtures, such as creating a database or
  migrating it, and `call` is the tests themselves. Frontend phases: `environment` (jsdom),
  `setup`, `import` and `tests`.
- Both suites run files side by side, so the phases add up to more than the suite took.
- A run overwrites the last one, and a run of some files times only those. A frontend run
  with arguments of its own is not timed.
- In CI, each test job shows the report in the run's summary. After a run on `main`,
  `perf-publish.yml` adds it to the `perf-data` branch under `suites/`.
- Nothing blocks on these times. The same suite takes 17 to 33 minutes on GitHub's computers,
  so compare several runs, or two on one computer.
- Making a suite faster must not remove, skip or weaken a test.
