---
type: runbook
---

# Making one thing faster, and proving it

For a session that is asked to improve performance and has no other context. One unit makes one bottleneck smaller. [ADR 0061](../Decisions/0061-performance-measurement-infrastructure.md) has the reasons behind these rules, and `perf/README.md` describes the tools.

A human starts each unit and merges it. Nothing here runs by itself.

## Where to start: what the first runs showed

From two full local runs on 2026-12-26 with the dataset of `perf/README.md`. Retake them before you rely on them, because the home feed was still changing.

| Finding | Evidence | State |
| --- | --- | --- |
| On a slow phone connection, a first visit to home takes 1.75 s, of which about 1.1 s is waiting for JavaScript | `home-guest-mobile`: 182 kB of JavaScript over the network | Cause: a guest's feed request waited for the entry. Since 2026-12-27 `index.html` sends it (four cards at 1.31 s instead of 1.74 s). The scenario is now version 2 and ends later, so its times are a new series |
| The feed's two ranking queries take most of a feed request | about 90 ms and 30 ms of a 150 ms request, `api-feed-user` | Measured. No query plan read yet |
| With 20 visitors at once, the `load` profile fails its own limit on the feed | p95 701 ms on `main` and 730 ms with these changes, against 500; the median was 505 ms in the second run | Measured, one computer. Cause unknown |
| The season and record pages wait about 250 ms before they ask for data | an empty gap in the waterfalls of `season-open` and `records-top` | React's 300 ms hold after a loading placeholder fits it. Hypothesis |
| Every signed-in request first asks PostgreSQL whether the `account_authorities` table exists; a like asks three times | about 1 ms each time, `ready()` in `backend/app/users/lifecycle.py` | Measured. It is a deliberate migration guard: ask before removing it |
| The record holders' route runs 16 statements | `records-top`, `/events/records/holders` | Measured, when the answer is not cached |

**In production, look at cold starts first.** From the [AWS runbook](performance-aws-runbook.md), 19 to 26 December 2026: 195 of 3,610 API invocations started a new container, about 2.2 s each (median). The slowest 5 % of calls took 3.7 to 6.1 s on six of the seven days, while the median was 60 to 80 ms on most. The database was about 4 % busy. The local runs cannot show this.

Two automatic checks cover it. The `cold-start` job loads the Lambda image on each pull request that touches the backend or `perf/`, and fails if app files are uncompiled or too many modules load. Once a day `perf-publish.yml` times the live site's first call against the next ones, and [the `perf-data` branch](https://github.com/DavidDems/fanwire/blob/perf-data/README.md) lists the results. To see where a slow start went, read the Api log's `cold start` line: `load_cpu_ms` is Python and the imports, and the rest are the waits.

**The test suites are a bottleneck of their own**, because every change waits for them. `backend-test` took 17 to 33 minutes on GitHub until #414, and 7 to 8 in its first two runs after it. The newest times are in [`latest-suites/summary.md`](https://github.com/DavidDems/fanwire/blob/perf-data/latest-suites/summary.md), and `perf/README.md` "Timing the tests" says how to read them. The same steps apply: evidence, cause, one change, compare. The proof is the suite's time over several runs with the same number of tests passing.

## 1. Choose from evidence

1. Read the newest report: [`latest/summary.md` on the `perf-data` branch](https://github.com/DavidDems/fanwire/blob/perf-data/latest/summary.md). If that branch does not exist yet, make a report with step 2.
2. Measure `main` on this computer. Timings from another computer cannot be compared with yours.
   ```powershell
   powershell -File perf/measure.ps1 -Out perf/results/runs/before
   ```
   ```powershell
   python -m perf.report perf/results/runs/before --out perf/results/report-before
   ```
3. Take the highest entry in "Bottlenecks" that is in this repository's control. Open its waterfall. Look at the route's statement count and at "Statements that ran more than once in one request".
4. Read `perf/annotations.json`, if it exists, for what earlier sessions tried. Those notes are opinion.

The ranking says where the time went. It does not say what a fix would gain. `browser` time in particular can be waiting that no code change removes.

## 2. Explain it before changing it

Write down the cause as something that can be wrong, for example "the feed runs one query per post for its game". Then find the evidence that would disprove it:

- a repeated fingerprint in the statement table: a query in a loop;
- one slow statement: run `EXPLAIN (ANALYZE, BUFFERS)` on it against `postgres-perf`;
- a long `connection` step: the pool is too small, or something holds a connection;
- long `handler` or `framework` time: Python work, so profile that function;
- requests one after another in the waterfall that do not need each other's result.

If the evidence does not fit, go back to step 1. A plausible cause is not a finding.

## 3. Specify the unit

Write an ordinary task spec ([director sessions](director-sessions.md)). Its criteria name:

- the bottleneck's id, the scenario and the route;
- the count that must fall, with its value before and after (statements per request, response bytes, JavaScript bytes). A count is the same on every computer, so it is the proof;
- the timing expected to fall, as information;
- what must not change: the response's content, its order, its permissions.

Test the count in the backend suite where possible, so that the improvement cannot be lost without a failing test.

## 4. Change, then measure again

1. Test first, as for any unit.
2. Measure the change with the same scenarios on the same computer, with nothing else running.
   ```powershell
   powershell -File perf/measure.ps1 -Out perf/results/runs/after
   ```
   ```powershell
   python -m perf.compare perf/results/runs/before perf/results/runs/after
   ```
3. A count that did not fall means that the change did not do what step 2 said. Do not keep it for another reason.
4. A timing marked `within noise` is not an improvement. Say so in the pull request. More iterations (`-Iterations 20`) narrow the noise.
5. For a change under `backend/app/`, also run the `load` profile, which the pull request template asks for.

Put both sides of the comparison in the pull request, including anything that got worse.

## 5. Lock the gain in

A lower count is only safe when its budget is lowered too. `perf/budgets.json` and `perf/scenarios/` are closed to agents' branches, so this is a second, Director pull request, merged after the first.

If the note would help the next session, add the bottleneck's id and one or two sentences to `perf/annotations.json`, also when the attempt failed.

## What is not allowed

- Raising a budget, or removing a scenario, a step or an iteration, to make a check pass. `python -m perf.check --shrunk` lists each of these in every pull request.
- Skipping work that the user needs: fewer results, missing fields, a stale answer nobody agreed to.
- Weakening an authorization check, a rate limit or input validation to save time.
- Switching instrumentation off for the measured run.
- Any load test against the live site. Production evidence is read with the [AWS runbook](performance-aws-runbook.md).
- A change to AWS resources without the human's yes.
