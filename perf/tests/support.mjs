// Shared fixtures of the runner tests (PERF-004): a scenario, a small OpenAPI file and a local
// server that stands in for the backend and for the built frontend.

import assert from 'node:assert/strict';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { randomBytes } from 'node:crypto';

export const SPAN_KEYS = [
  'attributes',
  'clock',
  'end_ns',
  'name',
  'parent_id',
  'span_id',
  'start_ns',
  'status',
  'trace_id',
];

const OPENAPI = {
  openapi: '3.1.0',
  info: { title: 'fixture', version: '1' },
  paths: {
    '/feed': { get: {} },
    '/feed/thread/{post_id}': { get: {} },
    '/events/games': { get: {} },
    // The parameter is declared before the literal on purpose.
    '/events/games/{game_id}': { get: {} },
    '/events/games/recent': { get: {} },
    '/events/records': { get: {} },
    '/posts': { post: {} },
    '/posts/{post_id}': { get: {}, delete: {} },
    '/search/posts': { get: {} },
    '/users/me': { get: {}, patch: {} },
    '/users/{user_id}': { get: {} },
    '/users/{user_id}/follow': { post: {}, delete: {} },
  },
};

/** The span of a sample's measured trace that has no parent; there must be exactly one. */
export function rootOf(traceId, spans) {
  const roots = spans.filter((span) => span.trace_id === traceId && span.parent_id === null);
  assert.equal(roots.length, 1, `trace ${traceId} has ${roots.length} roots`);
  return roots[0];
}

/** The measured trace's root covers exactly the time that the sample reports. */
export function assertRootIsTheDuration(sample, spans) {
  const root = rootOf(sample.trace_id, spans);
  const rootMs = (Number(root.end_ns) - Number(root.start_ns)) / 1e6;
  // Only for rounding between nanoseconds and milliseconds.
  assert.ok(
    Math.abs(rootMs - sample.duration_ms) < 0.01,
    `the root lasts ${rootMs} ms and the sample ${sample.duration_ms} ms`,
  );
}

/** A new empty directory, removed when the test ends. */
export function tempDir(t) {
  const dir = mkdtempSync(join(tmpdir(), 'perf-004-'));
  t.after(() => rmSync(dir, { recursive: true, force: true, maxRetries: 5 }));
  return dir;
}

export function writeOpenapi(dir) {
  const path = join(dir, 'openapi.json');
  writeFileSync(path, JSON.stringify(OPENAPI));
  return path;
}

/** A valid API scenario with every key; the overrides replace whole keys. */
export function apiScenario(overrides = {}) {
  return {
    id: 'read-feed',
    version: 1,
    title: 'Read the feed',
    kind: 'api',
    auth: 'guest',
    cache: 'warm',
    network: 'none',
    vars: {},
    steps: [get('/feed')],
    complete_when: { route: '/feed', min_count: 1 },
    expect_routes: ['/feed'],
    iterations: 1,
    warmup: 0,
    ...overrides,
  };
}

/** A valid browser scenario with every key; the overrides replace whole keys. */
export function browserScenario(overrides = {}) {
  return apiScenario({
    id: 'open-home',
    title: 'Open the home page',
    kind: 'browser',
    steps: [{ goto: '/' }],
    complete_when: { selector: 'li', min_count: 1 },
    ...overrides,
  });
}

/** A `request` step that expects 200. */
export function get(path, more = {}) {
  return { request: { method: 'GET', path, status: 200 }, ...more };
}

/** A token shaped like a Cognito ID token; `marker` is its signature. */
export function idToken(marker) {
  const part = (value) => Buffer.from(JSON.stringify(value)).toString('base64url');
  const claims = {
    sub: 'perf-user-1',
    'cognito:username': 'perf-user-1',
    token_use: 'id',
    iat: 1_700_000_000,
    exp: 4_000_000_000,
  };
  return `${part({ alg: 'RS256', kid: 'k' })}.${part(claims)}.${marker}`;
}

/**
 * Starts a server on 127.0.0.1. `respond({method, path, query, headers, body})` returns
 * `{status, body, type, headers, delay, hang, drop}`, or nothing for a 404. The path comes without
 * an `/api` prefix. `hang` is `headers` (never answers) or `body` (never finishes the body).
 *
 * `seen` lists the requests in order of arrival. `spans` holds one backend server span for each
 * finished request that had a `traceparent`, as backend/app/perf_tracing.py writes it.
 */
export async function startServer(t, respond) {
  const seen = [];
  const spans = [];
  const server = createServer(async (req, res) => {
    const start = now();
    const url = new URL(req.url, 'http://localhost');
    const chunks = [];
    for await (const chunk of req) chunks.push(chunk);
    const request = {
      method: req.method,
      path: url.pathname.replace(/^\/api(?=\/)/, ''),
      query: url.searchParams,
      headers: req.headers,
      body: Buffer.concat(chunks).toString('utf8'),
    };
    seen.push(request);
    const answer = respond(request) ?? { status: 404, body: { detail: 'Not Found' } };
    if (answer.drop) return void req.socket.destroy();
    if (answer.hang === 'headers') return;
    if (answer.delay) await new Promise((resolve) => setTimeout(resolve, answer.delay));

    const { status = 200, body = {}, type = 'application/json' } = answer;
    const bytes = Buffer.from(typeof body === 'string' ? body : JSON.stringify(body));
    res.writeHead(status, {
      'content-type': type,
      'content-length': bytes.length,
      'cache-control': 'no-store',
      ...answer.headers,
    });
    if (answer.hang === 'body') return void res.write(bytes.subarray(0, 1));
    const [, traceId, parentId] = (req.headers.traceparent ?? '').split('-');
    if (parentId) spans.push(serverSpan(traceId, parentId, request, status, start));
    res.end(bytes);
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  t.after(() => {
    server.closeAllConnections();
    return new Promise((resolve) => server.close(resolve));
  });
  return { baseUrl: `http://127.0.0.1:${server.address().port}`, seen, spans };
}

function now() {
  return Math.round((performance.timeOrigin + performance.now()) * 1e6);
}

function serverSpan(traceId, parentId, request, status, start) {
  return backendSpan({
    trace_id: traceId,
    parent_id: parentId,
    name: `${request.method} ${request.path}`,
    start_ns: start,
    end_ns: now(),
    attributes: {
      'http.request.method': request.method,
      'http.route': request.path,
      'http.response.status_code': status,
    },
  });
}

/** One backend span record; the caller gives its trace, parent, name and attributes. */
export function backendSpan(fields) {
  return {
    span_id: randomBytes(8).toString('hex'),
    clock: 'backend',
    start_ns: 1000,
    end_ns: 2000,
    status: 'ok',
    attributes: {},
    ...fields,
  };
}
