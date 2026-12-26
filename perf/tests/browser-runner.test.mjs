// Browser scenarios in the real Chrome, against a small page (PERF-004 criteria 6, 7, 9 to 12 and
// 15 to 17). Skipped when playwright-core or Chrome is missing: playwright-core is looked for in
// PERF_NODE_MODULES, then in frontend/node_modules.
//
// The pages read every response body, as the app does: Chrome may not report a response as finished
// while its body is unread.

import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { beforeEach, test } from 'node:test';

import { runBrowserScenario } from '../browser/run.mjs';
import { loadRoutes } from '../runner/routes.mjs';
import {
  assertRootIsTheDuration,
  browserScenario,
  idToken,
  rootOf,
  SPAN_KEYS,
  startServer,
  tempDir,
  writeOpenapi,
} from './support.mjs';

const skip = await reasonToSkip();

async function reasonToSkip() {
  const modules =
    process.env.PERF_NODE_MODULES ??
    fileURLToPath(new URL('../../frontend/node_modules', import.meta.url));
  try {
    const { chromium } = createRequire(import.meta.url)(join(modules, 'playwright-core'));
    await (await chromium.launch({ channel: 'chrome' })).close();
    return false;
  } catch (error) {
    const [firstLine] = String(error.message).split('\n');
    return `playwright-core from ${modules} could not start Chrome: ${firstLine}`;
  }
}

let routes;
beforeEach(async (t) => {
  routes = await loadRoutes(writeOpenapi(tempDir(t)));
});

function run(scenario, server, options = {}) {
  return runBrowserScenario(scenario, {
    baseUrl: server.baseUrl,
    routes,
    token: undefined,
    clientId: 'perf-client',
    iterations: scenario.iterations,
    warmup: scenario.warmup,
    timeoutMs: 10_000,
    ...options,
  });
}

/** A page whose app script is /app.js. */
const page = (body = '') => ({
  type: 'text/html',
  body:
    '<!doctype html><html><head><link rel="icon" href="data:,"></head>' +
    `<body>${body}<script src="/app.js"></script></body></html>`,
});
const script = (body, headers) => ({ type: 'text/javascript', body, headers });

/** Serves `html` at / and `js` at /app.js, and asks `api` for everything else. */
function site(js, { html = page(), headers, api = () => ({}) } = {}) {
  return (request) => {
    if (request.path === '/') return html;
    if (request.path === '/app.js') return script(js, headers);
    return api(request);
  };
}

// Adds one visible <li> after a request to /api/feed.
const LIST_FEED = `
  fetch('/api/feed').then((r) => r.json()).then(() => {
    document.body.append(Object.assign(document.createElement('li'), { textContent: 'a post' }));
  });`;

const byRoute = (sample, route) => sample.requests.filter((request) => request.route === route);

test('a page load reports its metrics and byte counts', { skip }, async (t) => {
  const js =
    `
    const until = performance.now() + 150;
    while (performance.now() < until);
    setTimeout(() => document.querySelector('h1').before(document.querySelector('#late')), 400);
    setTimeout(() => {
      document.body.append(Object.assign(document.createElement('li'), { textContent: 'done' }));
    }, 900);
    ` + `/*${'x'.repeat(50_000)}*/`;
  const html = page('<h1>Fanwire</h1><p>Text</p><div id="late" style="height:300px">Late</div>');
  const server = await startServer(t, site(js, { html }));

  const { samples } = await run(browserScenario(), server);

  const [sample] = samples;
  assert.equal(sample.completed, true);
  assert.ok(sample.duration_ms >= 850, `${sample.duration_ms} ms`);
  const metrics = sample.page;
  assert.deepEqual(
    Object.keys(metrics).sort(),
    ['cls', 'fcp_ms', 'js_bytes', 'lcp_ms', 'long_task_ms', 'total_bytes', 'ttfb_ms'],
  );
  assert.ok(metrics.ttfb_ms > 0);
  assert.ok(metrics.fcp_ms >= metrics.ttfb_ms);
  assert.ok(metrics.lcp_ms >= metrics.fcp_ms);
  assert.ok(metrics.cls > 0 && metrics.cls < 2, `layout shift ${metrics.cls}`);
  assert.ok(metrics.long_task_ms >= 140 && metrics.long_task_ms < 900, `${metrics.long_task_ms}`);
  // Counted as body bytes or as bytes on the wire, headers included.
  const near = (value, bytes) => value >= bytes && value < bytes + 2000;
  assert.ok(near(metrics.js_bytes, js.length), `${metrics.js_bytes} bytes of ${js.length}`);
  assert.ok(near(metrics.total_bytes, js.length + html.body.length), `${metrics.total_bytes}`);
});

test("a page's own files are named by their type and never as an API route", { skip }, async (t) => {
  // The page's address looks like the API route /posts/{post_id}.
  const html = {
    type: 'text/html',
    body:
      '<!doctype html><link rel="icon" href="data:,"><link rel="stylesheet" href="/app-RAWHASH.css">' +
      '<body><script src="/app-RAWHASH.js"></script></body>',
  };
  const answers = {
    '/posts/12': html,
    '/app-RAWHASH.css': { type: 'text/css', body: 'li { color: red }' },
    '/app-RAWHASH.js': script(LIST_FEED),
    '/feed': {},
  };
  const server = await startServer(t, ({ path }) => answers[path]);
  const scenario = browserScenario({ steps: [{ goto: '/posts/12' }] });

  const result = await run(scenario, server);

  const [sample] = result.samples;
  assert.equal(sample.completed, true);
  assert.deepEqual(sample.requests.map((request) => request.route).sort(), [
    '/feed',
    'static:document',
    'static:script',
    'static:stylesheet',
  ]);
  const names = result.spans.map((span) => span.attributes['http.route']).filter(Boolean);
  assert.deepEqual(names.sort(), sample.requests.map((request) => request.route).sort());
  assert.ok(!JSON.stringify(result).includes('RAW'), 'a raw URL was recorded');
});

test('a metric the browser never reported is null', { skip }, async (t) => {
  // Nothing is ever painted on this page.
  const server = await startServer(t, site("fetch('/api/feed').then((r) => r.text());"));
  const scenario = browserScenario({ complete_when: { route: '/feed', min_count: 1 } });

  const { samples } = await run(scenario, server);

  assert.equal(samples[0].completed, true);
  assert.equal(samples[0].page.fcp_ms, null);
  assert.equal(samples[0].page.lcp_ms, null);
  assert.ok(samples[0].page.ttfb_ms > 0);
});

test('requests that overlap each keep their own span and answer', { skip }, async (t) => {
  // The slow request starts first and ends last.
  const js = `
    const slow = fetch('/api/feed?q=RAWQUERY');
    const quick = fetch('/api/events/records');
    const lost = fetch('/api/nowhere/RAWID');
    Promise.all([slow, quick, lost].map((p) => p.then((r) => r.text()))).then(() => {
      document.body.append(Object.assign(document.createElement('li'), { textContent: 'done' }));
    });`;
  const answers = {
    '/feed': { body: 'é'.repeat(100), type: 'text/plain; charset=utf-8', delay: 300 },
    '/events/records': { body: 'ok', type: 'text/plain' },
  };
  const server = await startServer(t, site(js, { api: ({ path }) => answers[path] }));

  const result = await run(browserScenario(), server);

  const { samples, spans } = result;
  const [sample] = samples;
  const [feed] = byRoute(sample, '/feed');
  const [records] = byRoute(sample, '/events/records');
  const lost = byRoute(sample, 'unmatched').filter((request) => request.status === 404);
  assert.equal(byRoute(sample, '/feed').length, 1);
  assert.equal(byRoute(sample, '/events/records').length, 1);
  assert.equal(lost.length, 1);
  assert.deepEqual([feed.method, feed.status, feed.response_bytes], ['GET', 200, 200]);
  assert.deepEqual([records.method, records.status, records.response_bytes], ['GET', 200, 2]);
  assert.ok(feed.duration_ms >= 290, `${feed.duration_ms} ms`);
  assert.ok(records.duration_ms < feed.duration_ms);
  assert.ok(!JSON.stringify(result).includes('RAW'), 'a raw URL was recorded');

  const root = rootOf(sample.trace_id, spans);
  assertRootIsTheDuration(sample, spans);
  assert.equal(new Set(spans.map((span) => span.span_id)).size, spans.length);
  for (const span of spans) {
    assert.deepEqual(Object.keys(span).sort(), SPAN_KEYS);
    assert.equal(span.clock, 'runner');
    assert.equal(span.trace_id, sample.trace_id);
  }
  const spanOf = (request) => spans.find((span) => span.span_id === request.span_id);
  assert.equal(spanOf(feed).parent_id, root.span_id);
  assert.equal(spanOf(records).parent_id, root.span_id);
  assert.ok(spanOf(records).start_ns < spanOf(feed).end_ns, 'the spans do not overlap');
  for (const [path, request] of [
    ['/feed', feed],
    ['/events/records', records],
    ['/nowhere/RAWID', lost[0]],
  ]) {
    const { headers } = server.seen.find((seen) => seen.path === path);
    assert.equal(headers.traceparent, `00-${sample.trace_id}-${request.span_id}-01`, path);
  }
});

test('what happens before the measured step is not measured', { skip }, async (t) => {
  const js =
    LIST_FEED +
    `
    document.querySelector('#more').onclick = () => fetch('/api/events/records')
      .then((r) => r.text())
      .then(() => document.body.append(document.createElement('hr')));
    ` + `/*${'x'.repeat(50_000)}*/`;
  const html = page('<button id="more">More</button>');
  const server = await startServer(
    t,
    site(js, {
      html,
      api: ({ path }) => (path === '/feed' ? { delay: 1500 } : { body: 'r'.repeat(3000) }),
    }),
  );
  const scenario = browserScenario({
    steps: [
      { goto: '/' },
      { wait: { selector: 'li', min_count: 1 } },
      { click: '#more', measure: true },
    ],
    complete_when: { selector: 'hr', min_count: 1 },
  });

  const { samples, spans } = await run(scenario, server);

  const [sample] = samples;
  assert.equal(sample.completed, true);
  assert.deepEqual(byRoute(sample, '/feed').map(({ measured }) => measured), [false]);
  assert.deepEqual(byRoute(sample, '/events/records').map(({ measured }) => measured), [true]);
  assert.ok(sample.duration_ms < 1400, `${sample.duration_ms} ms counts the page load`);
  assertRootIsTheDuration(sample, spans);
  const [setup] = byRoute(sample, '/feed');
  const [measured] = byRoute(sample, '/events/records');
  assert.equal(measured.trace_id, sample.trace_id);
  assert.notEqual(setup.trace_id, sample.trace_id);
  const setupSpan = spans.find((span) => span.span_id === setup.span_id);
  assert.equal(setupSpan.trace_id, setup.trace_id);
  assert.equal(setupSpan.parent_id, rootOf(setup.trace_id, spans).span_id);
  const { total_bytes } = sample.page;
  assert.ok(total_bytes >= 3000 && total_bytes < 10_000, `${total_bytes} bytes`);
});

test('a request started before the measurement does not complete it', { skip }, async (t) => {
  // The page's own request is still running at the click and ends well before the click's request.
  const load = "fetch('/api/feed').then((r) => r.text())";
  const js = `
    ${load};
    document.querySelector('button').onclick = () => ${load};
    setTimeout(() => {
      document.body.append(Object.assign(document.createElement('li'), { textContent: 'ready' }));
    }, 100);`;
  let feeds = 0;
  const server = await startServer(
    t,
    site(js, {
      html: page('<button>More</button>'),
      api: () => ({ delay: ++feeds === 1 ? 800 : 1600 }),
    }),
  );
  const scenario = browserScenario({
    steps: [
      { goto: '/' },
      { wait: { selector: 'li', min_count: 1 } },
      { click: 'button', measure: true },
    ],
    complete_when: { route: '/feed', min_count: 1 },
  });

  const { samples, spans } = await run(scenario, server);

  assert.equal(samples[0].completed, true);
  assert.ok(samples[0].duration_ms >= 1590, `completed after ${samples[0].duration_ms} ms`);
  assertRootIsTheDuration(samples[0], spans);
});

test('only a cold scenario starts every iteration with an empty cache', { skip }, async (t) => {
  const scripts = async (cache) => {
    const server = await startServer(
      t,
      site(LIST_FEED, { headers: { 'cache-control': 'public, max-age=3600' } }),
    );
    const { samples } = await run(browserScenario({ cache, iterations: 2, warmup: 1 }), server);
    assert.deepEqual(
      samples.map((sample) => sample.completed),
      [true, true],
    );
    return server.seen.filter((request) => request.path === '/app.js').length;
  };

  assert.equal(await scripts('cold'), 3);
  assert.equal(await scripts('warm'), 1);
});

test('a slow mobile network is slower', { skip }, async (t) => {
  const js = `${LIST_FEED}/*${'x'.repeat(100_000)}*/`;
  const server = await startServer(t, site(js));

  const none = await run(browserScenario(), server);
  const slow = await run(browserScenario({ network: 'slow-mobile' }), server);

  assert.equal(slow.samples[0].completed, true);
  const difference = slow.samples[0].duration_ms - none.samples[0].duration_ms;
  assert.ok(difference > 250, `only ${difference} ms slower`);
});

test('a page that never completes is stored as not completed', { skip }, async (t) => {
  // Of the three items one is hidden, and the feed hangs in the second iteration only.
  let feeds = 0;
  const items = '<li>one</li><li style="display:none">two</li>';
  const server = await startServer(
    t,
    site(LIST_FEED, {
      html: page(items),
      api: () => (++feeds === 2 ? { hang: 'headers' } : {}),
    }),
  );
  const scenario = (min_count, iterations) =>
    browserScenario({ complete_when: { selector: 'li', min_count }, iterations });

  const twoVisible = await run(scenario(2, 3), server, { timeoutMs: 1500 });
  const threeVisible = await run(scenario(3, 1), server, { timeoutMs: 1000 });

  assert.deepEqual(
    twoVisible.samples.map((sample) => sample.completed),
    [true, false, true],
  );
  assert.deepEqual(
    threeVisible.samples.map((sample) => sample.completed),
    [false],
  );
});

test('type, scroll-end and variables act on the page', { skip }, async (t) => {
  const js = `
    const load = (path) => fetch(path).then((r) => r.text());
    document.querySelector('input').oninput = ({ target }) => {
      const { value } = target;
      if (value.endsWith('!')) load('/api/search/posts?q=' + encodeURIComponent(value));
    };
    let asked = false;
    addEventListener('scroll', () => {
      const left = document.documentElement.scrollHeight - innerHeight - scrollY;
      if (left < 5 && !asked) { asked = true; load('/api/events/records'); }
    });`;
  const html = page('<input><div style="height:5000px">tall</div>');
  const server = await startServer(t, (request) => {
    if (request.path === '/games/302') return html;
    if (request.path === '/events/games') return { body: { items: [{ id: 302 }] } };
    return site(js)(request);
  });
  const scenario = browserScenario({
    vars: { game_id: { path: '/api/events/games', value: 'items.0.id' } },
    steps: [
      { goto: '/games/{game_id}' },
      { type: { selector: 'input', text: 'dunk {unique}!' } },
      { wait: { route: '/search/posts', min_count: 1 } },
      { 'scroll-end': true },
    ],
    complete_when: { route: '/events/records', min_count: 1 },
    iterations: 2,
  });

  const { samples } = await run(scenario, server);

  assert.deepEqual(
    samples.map((sample) => sample.completed),
    [true, true],
  );
  const searches = server.seen.filter((request) => request.path === '/search/posts');
  const texts = searches.map((request) => request.query.get('q'));
  assert.equal(new Set(texts).size, 2);
  assert.ok(texts.every((text) => /^dunk \S+!$/.test(text)), texts.join());
  assert.equal(server.seen.filter((request) => request.path === '/events/games').length, 1);
});

test('a signed-in page finds its session before it loads', { skip }, async (t) => {
  // Reads the keys as amazon-cognito-identity-js does.
  const js = `
    const prefix = 'CognitoIdentityServiceProvider.perf-client.';
    const user = localStorage.getItem(prefix + 'LastAuthUser');
    const item = (key) => localStorage.getItem(prefix + user + '.' + key);
    const headers = user ? {
      authorization: 'Bearer ' + item('idToken'),
      'x-access': item('accessToken'),
      'x-refresh': item('refreshToken') ? 'yes' : 'no',
      'x-drift': item('clockDrift'),
    } : {};
    fetch('/api/users/me', { headers }).then((r) => r.text());`;
  const token = idToken('TOKENMARKER');
  const server = await startServer(t, site(js, { api: () => ({ body: { bio: 'BODYMARKER' } }) }));
  const scenario = (auth) =>
    browserScenario({ auth, complete_when: { route: '/users/me', min_count: 1 } });

  const user = await run(scenario('user'), server, { token });
  const guest = await run(scenario('guest'), server, { token });

  assert.equal(user.samples[0].completed, true);
  assert.equal(guest.samples[0].completed, true);
  const [asUser, asGuest] = server.seen.filter((request) => request.path === '/users/me');
  assert.equal(asUser.headers.authorization, `Bearer ${token}`);
  assert.equal(asUser.headers['x-access'], token);
  assert.equal(asUser.headers['x-refresh'], 'yes');
  assert.equal(asUser.headers['x-drift'], '0');
  assert.equal(asGuest.headers.authorization, undefined);
  // evidence.test.mjs checks that the writer adds neither.
  assert.doesNotMatch(JSON.stringify([user, guest]), /TOKENMARKER|BODYMARKER/);
});

test('a host that is not local is refused before a browser starts', async () => {
  let launches = 0;
  const chromium = {
    launch: async () => {
      launches += 1;
      throw new Error('launched');
    },
  };
  await assert.rejects(async () =>
    run(browserScenario(), { baseUrl: 'http://localhost.evil.test' }, { chromium }),
  );
  assert.equal(launches, 0);
});
