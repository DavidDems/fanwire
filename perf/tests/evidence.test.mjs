// The evidence directory and the check of expected routes (PERF-004 criteria 4, 5, 8 and 12).

import assert from 'node:assert/strict';
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';

import { runApiScenario } from '../runner/api.mjs';
import { checkExpectedRoutes, writeEvidence } from '../runner/evidence.mjs';
import { loadRoutes } from '../runner/routes.mjs';
import {
  apiScenario,
  backendSpan,
  get,
  idToken,
  startServer,
  tempDir,
  writeOpenapi,
} from './support.mjs';

const TRACE = 'a'.repeat(32);
const OTHER_TRACE = 'b'.repeat(32);
const ROOT = '1'.repeat(16);
const REQUEST = '2'.repeat(16);

function sample(overrides = {}) {
  return {
    scenario: 'read-feed',
    iteration: 1,
    completed: true,
    duration_ms: 12.5,
    trace_id: TRACE,
    page: null,
    requests: [request()],
    ...overrides,
  };
}

function request(overrides = {}) {
  return {
    trace_id: TRACE,
    span_id: REQUEST,
    method: 'GET',
    route: '/feed',
    status: 200,
    duration_ms: 10,
    response_bytes: 2,
    measured: true,
    ...overrides,
  };
}

function runnerSpans(trace_id = TRACE) {
  const common = { trace_id, clock: 'runner', status: 'ok', attributes: {} };
  return [
    { ...common, span_id: ROOT, parent_id: null, name: 'read-feed', start_ns: 0, end_ns: 9000 },
    { ...common, span_id: REQUEST, parent_id: ROOT, name: 'GET /feed', start_ns: 1, end_ns: 8000 },
  ];
}

function serverSpan(route, trace_id = TRACE) {
  return backendSpan({
    trace_id,
    parent_id: REQUEST,
    name: `GET ${route}`,
    attributes: {
      'http.request.method': 'GET',
      'http.route': route,
      'http.response.status_code': 200,
    },
  });
}

function evidence(overrides = {}) {
  return {
    meta: { commit: 'c0ffee' },
    scenarios: [{ ...apiScenario(), sha256: 'd'.repeat(64) }],
    samples: [sample()],
    spans: [...runnerSpans(), serverSpan('/feed')],
    statements: [],
    ...overrides,
  };
}

/** Whether `wanted` is a value anywhere inside `value`. */
function holds(value, wanted) {
  if (value === wanted) return true;
  return typeof value === 'object' && value !== null
    ? Object.values(value).some((item) => holds(item, wanted))
    : false;
}

async function write(...args) {
  return await writeEvidence(...args);
}

const readRun = (dir) => JSON.parse(readFileSync(join(dir, 'run.json'), 'utf8'));

test('a run is two files in a new directory', async (t) => {
  const out = join(tempDir(t), 'runs', 'one');
  const given = evidence();

  await write(out, given);

  assert.deepEqual(readdirSync(out).sort(), ['run.json', 'spans.jsonl']);
  const lines = readFileSync(join(out, 'spans.jsonl'), 'utf8').trimEnd().split('\n');
  assert.deepEqual(
    lines.map((line) => JSON.parse(line)),
    given.spans,
  );
});

test('run.json holds the schema, the metadata, scenarios, samples and statements', async (t) => {
  const out = join(tempDir(t), 'run');
  const reason = 'docker did not answer';
  const statement = {
    query: 'SELECT * FROM posts WHERE id = $1',
    calls: 41,
    total_ms: 82.5,
    mean_ms: 2.0125,
    rows: 43,
  };
  const given = evidence({
    meta: { commit: 'c0ffee', workers: 77, postgres: { value: null, reason } },
    statements: [statement],
  });

  await write(out, given);

  const run = readRun(out);
  assert.equal(run.schema, 1);
  assert.deepEqual(run.samples, given.samples);
  for (const value of ['c0ffee', 77, reason]) {
    assert.ok(holds(run, value), `${value} was lost`);
  }
  assert.ok(holds(run.scenarios, 'read-feed'));
  assert.ok(holds(run.scenarios, 'd'.repeat(64)));
  for (const value of Object.values(statement)) {
    assert.ok(holds(run.statements, value), `${value} was lost from the statements`);
  }
});

test('a page metric that was not reported stays null', async (t) => {
  const out = join(tempDir(t), 'run');
  const page = {
    ttfb_ms: 3,
    fcp_ms: null,
    lcp_ms: null,
    cls: null,
    long_task_ms: null,
    js_bytes: 100,
    total_bytes: 200,
  };
  await write(out, evidence({ samples: [sample({ page })] }));
  assert.deepEqual(readRun(out).samples[0].page, page);
});

test('an existing directory is refused and left as it was', async (t) => {
  const empty = tempDir(t);
  const used = join(tempDir(t), 'used');
  mkdirSync(used);
  writeFileSync(join(used, 'run.json'), 'earlier');

  await assert.rejects(write(empty, evidence()));
  await assert.rejects(write(used, evidence()));

  assert.deepEqual(readdirSync(empty), []);
  assert.deepEqual(readdirSync(used), ['run.json']);
  assert.equal(readFileSync(join(used, 'run.json'), 'utf8'), 'earlier');
});

test('no file holds a token, a response body or a raw URL', async (t) => {
  const token = idToken('TOKENMARKER');
  const server = await startServer(t, ({ path }) => {
    if (path === '/events/games') return { body: { id: 'URLMARKER' } };
    const body = { detail: 'BODYMARKER' };
    const headers = { 'x-extra': 'HEADERMARKER' };
    return path === '/feed' ? { body, headers } : { body, headers, status: 500 };
  });
  const scenario = {
    ...apiScenario({
      auth: 'user',
      vars: { thing: { path: '/events/games', value: 'id' } },
      steps: [get('/feed?q={thing}'), get('/posts/{thing}')],
      complete_when: { route: '/posts/{post_id}', min_count: 1 },
      iterations: 2,
    }),
    sha256: 'd'.repeat(64),
  };
  const result = await runApiScenario(scenario, {
    baseUrl: server.baseUrl,
    routes: await loadRoutes(writeOpenapi(tempDir(t))),
    token,
    iterations: 2,
    warmup: 0,
    timeoutMs: 400,
  });
  assert.equal(server.seen[1].headers.authorization, `Bearer ${token}`);
  assert.equal(result.samples.length, 2);

  const out = join(tempDir(t), 'run');
  await write(out, evidence({ scenarios: [scenario], ...result }));

  for (const name of readdirSync(out)) {
    const text = readFileSync(join(out, name), 'utf8');
    for (const secret of [token, 'TOKENMARKER', 'BODYMARKER', 'HEADERMARKER', 'URLMARKER']) {
      assert.ok(!text.includes(secret), `${name} holds ${secret}`);
    }
  }
});

/** The problems found, as one text, whether they are returned or thrown. */
async function problems(scenarios, samples, spans) {
  let found;
  try {
    found = await checkExpectedRoutes(scenarios, samples, spans);
  } catch (error) {
    found = error;
  }
  return [found ?? []].flat().map(String).join('\n');
}

test('a route that was requested and served is no problem', async () => {
  const { scenarios, samples, spans } = evidence();
  assert.equal(await problems(scenarios, samples, spans), '');
});

test('a route that was never requested is reported with its scenario', async () => {
  const { samples, spans } = evidence();
  const scenarios = [apiScenario({ expect_routes: ['/feed', '/events/records'] })];

  const text = await problems(scenarios, samples, spans);

  assert.match(text, /read-feed/);
  assert.match(text, /\/events\/records/);
});

test('a route without a server span is reported, whatever else the backend did', async () => {
  const { scenarios, samples } = evidence();
  const query = backendSpan({ trace_id: TRACE, parent_id: REQUEST, name: 'db.query' });
  for (const spans of [runnerSpans(), [...runnerSpans(), query]]) {
    const text = await problems(scenarios, samples, spans);
    assert.match(text, /read-feed/);
    assert.match(text, /\/feed/);
  }
});

test("another scenario's requests and spans do not count", async () => {
  const scenarios = [apiScenario(), apiScenario({ id: 'other-one', expect_routes: ['/feed'] })];
  const own = [sample(), sample({ scenario: 'other-one', trace_id: OTHER_TRACE, requests: [] })];
  const { spans } = evidence();

  const unrequested = await problems(scenarios, own, [...spans, ...runnerSpans(OTHER_TRACE)]);
  assert.match(unrequested, /other-one/);
  assert.doesNotMatch(unrequested, /read-feed/);

  own[1].requests = [request({ trace_id: OTHER_TRACE })];
  const unserved = await problems(scenarios, own, [...spans, ...runnerSpans(OTHER_TRACE)]);
  assert.match(unserved, /other-one/);
  assert.doesNotMatch(unserved, /read-feed/);
});
