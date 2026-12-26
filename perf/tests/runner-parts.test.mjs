// The runner's pure parts: route templates, the host check, trace headers and variables
// (PERF-004 criteria 6, 9, 11 and 16).

import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import test from 'node:test';

import { assertLocal } from '../runner/hosts.mjs';
import { loadRoutes, matchRoute } from '../runner/routes.mjs';
import { traceparent } from '../runner/spans.mjs';
import { substitute } from '../runner/vars.mjs';
import { tempDir, writeOpenapi } from './support.mjs';

test('a request is named by its route template', async (t) => {
  const routes = await loadRoutes(writeOpenapi(tempDir(t)));
  const cases = [
    ['GET', '/feed', '/feed'],
    ['GET', '/feed/thread/16000', '/feed/thread/{post_id}'],
    ['GET', '/feed?cursor=abc&limit=20', '/feed'],
    ['GET', '/api/feed/thread/16000?x=/users/1', '/feed/thread/{post_id}'],
    ['DELETE', '/posts/7', '/posts/{post_id}'],
    // A literal segment beats a parameter, whichever is declared first.
    ['GET', '/events/games/recent', '/events/games/recent'],
    ['GET', '/events/games/300', '/events/games/{game_id}'],
    ['GET', '/users/me', '/users/me'],
    // The literal `/users/me` has no `/follow`, so the parameter is the only match.
    ['POST', '/users/me/follow', '/users/{user_id}/follow'],
  ];
  for (const [method, path, expected] of cases) {
    assert.equal(matchRoute(routes, method, path), expected, `${method} ${path}`);
  }
});

test('a request that fits no template is unmatched', async (t) => {
  const routes = await loadRoutes(writeOpenapi(tempDir(t)));
  const cases = [
    ['GET', '/'],
    ['GET', '/nowhere/42'],
    ['GET', '/feed/thread'],
    ['GET', '/feed/thread/1/2'],
    ['GET', '/apifeed'],
    ['GET', '/assets/index-abc.js'],
    ['DELETE', '/feed'],
  ];
  for (const [method, path] of cases) {
    assert.equal(matchRoute(routes, method, path), 'unmatched', `${method} ${path}`);
  }
});

test("the backend's own OpenAPI file can be read", async () => {
  const path = fileURLToPath(new URL('../../backend/openapi.json', import.meta.url));
  const routes = await loadRoutes(path);
  assert.equal(matchRoute(routes, 'GET', '/api/feed/thread/5'), '/feed/thread/{post_id}');
});

test('the three local hosts are allowed', () => {
  for (const url of [
    'http://localhost:8002',
    'http://127.0.0.1:4190/',
    'http://backend-perf:8001',
    'http://LOCALHOST:8002',
  ]) {
    assert.doesNotThrow(() => assertLocal(url), url);
  }
});

test('any other host is refused', () => {
  for (const url of [
    'https://fanwire.test',
    'http://localhost.evil.test',
    'http://127.0.0.1.evil.test',
    'http://backend-perf.evil.test',
    'http://evil-localhost',
    'http://localhost@evil.test/',
    'http://localhost:8002@evil.test/',
    'http://evil.test/?host=localhost',
    'http://evil.test/#@localhost',
    'http://evil.test\\@localhost/',
    'http://0.0.0.0:8002',
    'http://127.0.0.2:8002',
    'http://[::1]:8002',
    'http://[::ffff:127.0.0.1]:8002',
    'localhost:8002',
    '',
    undefined,
  ]) {
    assert.throws(() => assertLocal(url), `${url} was allowed`);
  }
});

test('the trace header is the W3C form of the span, marked as sampled', () => {
  const span = { trace_id: '0af7651916cd43dd8448eb211c80319c', span_id: '00f067aa0ba902b7' };
  assert.equal(
    traceparent(span),
    '00-0af7651916cd43dd8448eb211c80319c-00f067aa0ba902b7-01',
  );
});

test('names are replaced wherever text occurs in a value', () => {
  const vars = { game_id: 42, word: 'dunk' };
  assert.equal(substitute('/games/{game_id}?q={word}&r={word}', vars), '/games/42?q=dunk&r=dunk');

  const body = { text: '{word}!', tags: ['{word}', 'x'], nested: { n: 5, on: true, none: null } };
  assert.deepEqual(substitute(body, vars), {
    text: 'dunk!',
    tags: ['dunk', 'x'],
    nested: { n: 5, on: true, none: null },
  });
  assert.equal(body.text, '{word}!', 'the scenario itself was changed');
});

test('a value is inserted as it is', () => {
  assert.equal(substitute('<{word}>', { word: "$& $1 $'" }), "<$& $1 $'>");
});

test('an unknown name is an error that names it', () => {
  assert.throws(() => substitute('/games/{game_id}', {}), /game_id/);
  assert.throws(() => substitute({ a: ['{missing}'] }, { game_id: 1 }), /missing/);
  assert.throws(() => substitute('{constructor}', {}), /constructor/);
});

test('{unique} never repeats', () => {
  const texts = Array.from({ length: 1000 }, () => substitute('a {unique}', {}));
  assert.equal(new Set(texts).size, 1000);
  assert.ok(texts.every((text) => /^a \S+$/.test(text)));
});
