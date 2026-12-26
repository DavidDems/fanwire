// API scenarios against a real local server (PERF-004 criteria 6, 7, 9, 11, 12, 15, 16 and 17).

import assert from 'node:assert/strict';
import { beforeEach, test } from 'node:test';

import { runApiScenario } from '../runner/api.mjs';
import { loadRoutes } from '../runner/routes.mjs';
import {
  apiScenario,
  assertRootIsTheDuration,
  get,
  rootOf,
  SPAN_KEYS,
  startServer,
  tempDir,
  writeOpenapi,
} from './support.mjs';

let routes;
beforeEach(async (t) => {
  routes = await loadRoutes(writeOpenapi(tempDir(t)));
});

function run(scenario, server, options = {}) {
  return runApiScenario(scenario, {
    baseUrl: server.baseUrl,
    routes,
    token: undefined,
    iterations: scenario.iterations,
    warmup: scenario.warmup,
    timeoutMs: 5000,
    ...options,
  });
}

test('a sample records its iteration and each request in full', async (t) => {
  const text = 'é'.repeat(100); // 200 bytes
  const server = await startServer(t, ({ path }) =>
    path === '/feed/thread/16000' ? { body: text, delay: 60 } : { body: {} },
  );
  const scenario = apiScenario({
    steps: [get('/feed/thread/16000?limit=5'), get('/events/records')],
    complete_when: { route: '/events/records', min_count: 1 },
  });

  const { samples } = await run(scenario, server);

  assert.equal(samples.length, 1);
  const [sample] = samples;
  assert.deepEqual(
    Object.keys(sample).sort(),
    ['completed', 'duration_ms', 'iteration', 'page', 'requests', 'scenario', 'trace_id'],
  );
  assert.equal(sample.scenario, 'read-feed');
  assert.equal(sample.completed, true);
  assert.equal(sample.page, null);
  assert.ok(sample.duration_ms >= 55 && sample.duration_ms < 5000, `${sample.duration_ms} ms`);

  const [thread, records] = sample.requests;
  assert.equal(sample.requests.length, 2);
  assert.deepEqual(Object.keys(thread).sort(), [
    'duration_ms',
    'measured',
    'method',
    'response_bytes',
    'route',
    'span_id',
    'status',
    'trace_id',
  ]);
  assert.equal(thread.method, 'GET');
  assert.equal(thread.route, '/feed/thread/{post_id}');
  assert.equal(thread.status, 200);
  assert.equal(thread.response_bytes, 200);
  assert.equal(thread.measured, true, 'without a measured step everything is measured');
  assert.ok(thread.duration_ms >= 55, `${thread.duration_ms} ms`);
  assert.ok(sample.duration_ms >= thread.duration_ms);
  assert.equal(records.route, '/events/records');
});

test('an iteration is one trace, and the server is told the span of each request', async (t) => {
  const server = await startServer(t, () => ({}));
  const scenario = apiScenario({ steps: [get('/feed'), get('/events/records')], iterations: 2 });

  const { samples, spans } = await run(scenario, server);

  assert.equal(new Set(samples.map((sample) => sample.trace_id)).size, 2);
  assert.equal(new Set(spans.map((span) => span.span_id)).size, spans.length);
  const sent = server.seen.map((request) => request.headers.traceparent);
  const expected = [];
  for (const sample of samples) {
    const own = spans.filter((span) => span.trace_id === sample.trace_id);
    const root = rootOf(sample.trace_id, spans);
    assertRootIsTheDuration(sample, spans);
    assert.equal(own.length, 3);
    for (const span of own) {
      assert.deepEqual(Object.keys(span).sort(), SPAN_KEYS);
      assert.equal(span.clock, 'runner');
      assert.equal(span.status, 'ok');
      assert.match(span.trace_id, /^[0-9a-f]{32}$/);
      assert.match(span.span_id, /^[0-9a-f]{16}$/);
      assert.ok(span.start_ns <= span.end_ns);
    }
    for (const request of sample.requests) {
      const span = own.find((candidate) => candidate.span_id === request.span_id);
      assert.equal(request.trace_id, sample.trace_id);
      assert.equal(span.parent_id, root.span_id);
      assert.ok(span.start_ns >= root.start_ns && span.end_ns <= root.end_ns);
      expected.push(`00-${request.trace_id}-${request.span_id}-01`);
    }
  }
  assert.deepEqual(sent, expected);
});

test('span times are nanoseconds since 1970', async (t) => {
  const server = await startServer(t, () => ({}));
  const before = Date.now() - 1000;
  const { spans } = await run(apiScenario(), server);
  for (const span of spans) {
    const ms = Number(span.start_ns) / 1e6;
    assert.ok(ms >= before && ms <= Date.now() + 1000, `${span.start_ns}`);
  }
});

test('warm-up iterations are run and leave no sample', async (t) => {
  const server = await startServer(t, () => ({}));

  const { samples, spans } = await run(apiScenario({ iterations: 3, warmup: 2 }), server);

  assert.equal(server.seen.length, 5);
  assert.equal(samples.length, 3);
  assert.equal(new Set(samples.map((sample) => sample.iteration)).size, 3);
  // Whatever is recorded of the warm-up, a trace without a root could not be analysed.
  const traces = new Set(spans.map((span) => span.trace_id));
  assert.equal(spans.filter((span) => span.parent_id === null).length, traces.size);
});

test('requests before the measured step are recorded and not measured', async (t) => {
  const server = await startServer(t, ({ path }) => ({ delay: path === '/feed' ? 400 : 0 }));
  const scenario = apiScenario({
    steps: [get('/feed'), get('/events/records', { measure: true }), get('/events/games')],
    complete_when: { route: '/events/games', min_count: 1 },
  });

  const { samples, spans } = await run(scenario, server);

  assert.deepEqual(
    samples[0].requests.map(({ route, measured }) => [route, measured]),
    [
      ['/feed', false],
      ['/events/records', true],
      ['/events/games', true],
    ],
  );
  assert.ok(samples[0].duration_ms < 390, `${samples[0].duration_ms} ms counts the first request`);

  // They have a trace of their own, so the measured trace holds nothing but the measurement.
  const [sample] = samples;
  const [setup, ...measured] = sample.requests;
  assertRootIsTheDuration(sample, spans);
  assert.notEqual(setup.trace_id, sample.trace_id);
  assert.ok(measured.every((request) => request.trace_id === sample.trace_id));
  for (const [index, request] of sample.requests.entries()) {
    const span = spans.find((candidate) => candidate.span_id === request.span_id);
    assert.equal(span.trace_id, request.trace_id);
    assert.equal(span.parent_id, rootOf(request.trace_id, spans).span_id);
    const { traceparent } = server.seen[index].headers;
    assert.equal(traceparent, `00-${request.trace_id}-${request.span_id}-01`);
  }
});

test('responses from before the measurement do not count towards completion', async (t) => {
  const server = await startServer(t, () => ({}));
  const steps = [get('/feed'), get('/feed', { measure: true })];
  const complete = (min_count) =>
    run(apiScenario({ steps, complete_when: { route: '/feed', min_count } }), server, {
      timeoutMs: 300,
    });

  assert.equal((await complete(1)).samples[0].completed, true);
  assert.equal((await complete(2)).samples[0].completed, false);
});

test('a request that fits no route is unmatched and its URL is nowhere', async (t) => {
  // The id comes from the server, so it is not in the scenario either.
  const server = await startServer(t, ({ path }) =>
    path === '/events/games' ? { body: { items: [{ id: 'RAWID77' }] } } : {},
  );
  const scenario = apiScenario({
    vars: { thing: { path: '/events/games', value: 'items.0.id' } },
    steps: [get('/nowhere/{thing}?token={thing}'), get('/feed')],
  });

  const result = await run(scenario, server);

  assert.equal(server.seen[1].path, '/nowhere/RAWID77');
  assert.equal(result.samples[0].requests[0].route, 'unmatched');
  assert.ok(!JSON.stringify(result).includes('RAWID77'));
  assert.ok(!JSON.stringify(result).includes('/nowhere'));
});

test('variables are read once, before the first iteration, and are not a sample', async (t) => {
  const server = await startServer(t, ({ path }) =>
    path === '/events/games' ? { body: { items: [{ id: 301 }, { id: 302 }] } } : {},
  );
  const scenario = apiScenario({
    vars: { game_id: { path: '/events/games?limit=2', value: 'items.1.id' } },
    steps: [get('/events/games/{game_id}')],
    complete_when: { route: '/events/games/{game_id}', min_count: 1 },
    iterations: 2,
    warmup: 1,
  });

  const { samples } = await run(scenario, server);

  assert.deepEqual(
    server.seen.map((request) => request.path),
    ['/events/games', '/events/games/302', '/events/games/302', '/events/games/302'],
  );
  assert.equal(server.seen[0].query.get('limit'), '2');
  assert.deepEqual(
    samples.map(({ requests }) => requests.map(({ route }) => route)),
    [['/events/games/{game_id}'], ['/events/games/{game_id}']],
  );
});

test('a variable that cannot be read never gives a completed sample', async (t) => {
  const server = await startServer(t, ({ path }) =>
    path === '/events/games' ? { body: { items: [] } } : {},
  );
  const scenario = apiScenario({
    vars: { game_id: { path: '/events/games', value: 'items.0.id' } },
    steps: [get('/feed?game={game_id}')],
  });

  // It may throw or report incomplete samples.
  const { samples } = await run(scenario, server).catch(() => ({ samples: [] }));
  assert.ok(!samples.some((sample) => sample.completed));
});

test('a JSON body is sent, with text that differs in every iteration', async (t) => {
  const server = await startServer(t, () => ({ status: 201 }));
  const scenario = apiScenario({
    steps: [
      {
        request: {
          method: 'POST',
          path: '/posts',
          body: { text: 'nice {unique}', tags: [1, null] },
          status: 201,
        },
      },
    ],
    complete_when: { route: '/posts', min_count: 1 },
    iterations: 2,
    warmup: 1,
  });

  const { samples } = await run(scenario, server);

  assert.ok(samples.every((sample) => sample.completed));
  const bodies = server.seen.map((request) => JSON.parse(request.body));
  assert.equal(new Set(bodies.map((body) => body.text)).size, 3);
  assert.ok(bodies.every((body) => /^nice \S+$/.test(body.text)));
  assert.deepEqual(bodies[0].tags, [1, null]);
  assert.ok(server.seen.every(({ headers }) => headers['content-type'].includes('json')));
});

test('only a signed-in scenario sends the token', async (t) => {
  const server = await startServer(t, () => ({}));
  await run(apiScenario({ auth: 'user' }), server, { token: 'MARKER' });
  await run(apiScenario({ auth: 'guest' }), server, { token: 'MARKER' });

  const [user, guest] = server.seen;
  assert.equal(user.headers.authorization, 'Bearer MARKER');
  assert.equal(guest.headers.authorization, undefined);
});

const FAILURES = {
  'never answers': { hang: 'headers' },
  'never finishes its body': { hang: 'body', body: { a: 1 } },
  'closes the connection': { drop: true },
  'answers with another status than expected': { status: 500 },
};

for (const [name, answer] of Object.entries(FAILURES)) {
  test(`an iteration whose server ${name} is stored as not completed`, async (t) => {
    // Only the second of three iterations fails.
    let count = 0;
    const server = await startServer(t, () => (++count === 2 ? answer : {}));

    const { samples, spans } = await run(apiScenario({ iterations: 3 }), server, {
      timeoutMs: 400,
    });

    assert.deepEqual(
      samples.map((sample) => sample.completed),
      [true, false, true],
    );
    rootOf(samples[1].trace_id, spans);
  });
}

test('too few finished responses do not complete an iteration', async (t) => {
  const server = await startServer(t, () => ({}));
  const complete_when = { route: '/feed', min_count: 2 };

  const once = await run(apiScenario({ complete_when }), server, { timeoutMs: 300 });
  const twice = await run(
    apiScenario({ complete_when, steps: [get('/feed'), get('/feed')] }),
    server,
  );

  assert.equal(once.samples[0].completed, false);
  assert.equal(twice.samples[0].completed, true);
});

test('a host that is not local is refused before any request', async () => {
  let calls = 0;
  const fetch = async () => {
    calls += 1;
    return new Response('{}');
  };
  await assert.rejects(async () =>
    run(apiScenario({ auth: 'user' }), { baseUrl: 'http://localhost.evil.test' }, {
      fetch,
      token: 'MARKER',
    }),
  );
  assert.equal(calls, 0);
});
