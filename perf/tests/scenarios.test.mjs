// The scenario loader and its published schema (PERF-004 criteria 2, 5, 15 and 16).

import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import test from 'node:test';

import { loadScenarios, ScenarioError } from '../runner/scenarios.mjs';
import { apiScenario, browserScenario, get, tempDir } from './support.mjs';

const schemaFile = new URL('../scenarios.schema.json', import.meta.url);
const schema = JSON.parse(readFileSync(schemaFile, 'utf8'));

const KEYS = [
  'id',
  'version',
  'title',
  'kind',
  'auth',
  'cache',
  'network',
  'vars',
  'steps',
  'complete_when',
  'expect_routes',
  'iterations',
  'warmup',
];

function without(scenario, key) {
  const { [key]: _, ...rest } = scenario;
  return rest;
}

const GOOD = {
  'an api scenario': apiScenario(),
  'a browser scenario': browserScenario(),
  'a cold, slow, signed-in scenario': browserScenario({
    auth: 'user',
    cache: 'cold',
    network: 'slow-mobile',
  }),
  'every browser step': browserScenario({
    vars: { game_id: { path: '/events/games', value: 'items.0.id' } },
    steps: [
      { goto: '/games/{game_id}' },
      { wait: { selector: 'main', min_count: 1 } },
      { wait: { route: '/feed', min_count: 2 } },
      { click: '#open' },
      { type: { selector: 'input', text: 'dunk {unique}' }, measure: true },
      { 'scroll-end': true },
    ],
  }),
  'a request with a body': apiScenario({
    steps: [
      get('/feed'),
      {
        request: { method: 'POST', path: '/posts', body: { text: 'hi {unique}' }, status: 201 },
        measure: true,
      },
    ],
    complete_when: { route: '/posts', min_count: 1 },
  }),
};

// Files the schema and the loader both refuse.
const BAD = {
  'an unknown key': { ...apiScenario(), color: 'red' },
  'no complete_when': without(apiScenario(), 'complete_when'),
  'no id': without(apiScenario(), 'id'),
  'no steps': without(apiScenario(), 'steps'),
  'an unknown kind': apiScenario({ kind: 'desktop' }),
  'an unknown auth': apiScenario({ auth: 'admin' }),
  'an unknown cache': apiScenario({ cache: 'tepid' }),
  'an unknown network': apiScenario({ network: 'fast' }),
  'iterations that are text': apiScenario({ iterations: '5' }),
  'zero iterations': apiScenario({ iterations: 0 }),
  'a negative warmup': apiScenario({ warmup: -1 }),
  'an unknown step': browserScenario({ steps: [{ hover: '#open' }] }),
  'two actions in one step': browserScenario({ steps: [{ goto: '/', click: '#open' }] }),
  'a step with an unknown key': browserScenario({ steps: [{ goto: '/', sleep: 5 }] }),
  'a type step without its text': browserScenario({ steps: [{ type: { selector: 'input' } }] }),
  'an empty complete_when': apiScenario({ complete_when: {} }),
  'a complete_when with both forms': browserScenario({
    complete_when: { selector: 'li', route: '/feed', min_count: 1 },
  }),
  'a fixed sleep as complete_when': browserScenario({ complete_when: { sleep_ms: 500 } }),
};

// Rules that compare two parts of a file. A schema need not express them.
const BAD_TO_THE_LOADER = {
  'two measured steps': apiScenario({
    steps: [get('/feed', { measure: true }), get('/feed', { measure: true })],
  }),
  'a request step in a browser scenario': browserScenario({ steps: [get('/feed')] }),
};

function write(dir, scenario, name = `${scenario.id}.json`) {
  writeFileSync(join(dir, name), JSON.stringify(scenario, null, 2));
}

async function load(...args) {
  return await loadScenarios(...args);
}

function namesFile(name) {
  return (error) => {
    assert.ok(error instanceof ScenarioError, `not a ScenarioError: ${error}`);
    assert.ok(error.message.includes(name), `${name} is not in: ${error.message}`);
    return true;
  };
}

/** Enough JSON Schema for this file: other keywords are ignored. */
function accepts(node, value) {
  if (node === true) return true;
  if (node === false) return false;
  if (node.$ref) {
    const target = node.$ref
      .split('/')
      .slice(1)
      .reduce((found, key) => found[key], schema);
    if (!accepts(target, value)) return false;
  }
  if (node.type && ![node.type].flat().some((type) => isType(type, value))) return false;
  if (node.enum && !node.enum.includes(value)) return false;
  if ('const' in node && node.const !== value) return false;
  if (typeof value === 'number' && value < (node.minimum ?? -Infinity)) return false;
  if (typeof value === 'number' && value <= (node.exclusiveMinimum ?? -Infinity)) return false;
  if (Array.isArray(value)) {
    if (value.length < (node.minItems ?? 0)) return false;
    if (node.items && !value.every((item) => accepts(node.items, item))) return false;
  } else if (isType('object', value)) {
    if ((node.required ?? []).some((key) => !Object.hasOwn(value, key))) return false;
    const size = Object.keys(value).length;
    if (size < (node.minProperties ?? 0) || size > (node.maxProperties ?? Infinity)) return false;
    for (const [key, item] of Object.entries(value)) {
      const known = Object.hasOwn(node.properties ?? {}, key);
      if (!accepts(known ? node.properties[key] : (node.additionalProperties ?? true), item)) {
        return false;
      }
    }
  }
  if (node.allOf && !node.allOf.every((branch) => accepts(branch, value))) return false;
  if (node.anyOf && !node.anyOf.some((branch) => accepts(branch, value))) return false;
  if (node.oneOf && node.oneOf.filter((branch) => accepts(branch, value)).length !== 1) return false;
  return true;
}

function isType(type, value) {
  if (type === 'integer') return Number.isInteger(value);
  if (type === 'array') return Array.isArray(value);
  if (type === 'null') return value === null;
  if (type === 'object') {
    return typeof value === 'object' && value !== null && !Array.isArray(value);
  }
  return typeof value === type;
}

test('the schema names exactly the thirteen keys and allows no other', () => {
  assert.deepEqual(Object.keys(schema.properties).sort(), [...KEYS].sort());
  assert.equal(schema.additionalProperties, false);
  assert.ok(schema.required.includes('complete_when'));
});

for (const [name, scenario] of Object.entries(GOOD)) {
  test(`the loader and the schema accept ${name}`, async (t) => {
    const dir = tempDir(t);
    write(dir, scenario);

    const [{ sha256, ...loaded }] = await load(dir);

    assert.deepEqual(loaded, scenario);
    assert.match(sha256, /^[0-9a-f]{64}$/);
    assert.ok(accepts(schema, scenario), 'the schema refuses it');
  });
}

for (const [name, scenario] of Object.entries(BAD)) {
  test(`the loader and the schema refuse ${name}`, async (t) => {
    const dir = tempDir(t);
    // Under its own name, so that the content is the only fault.
    const file = `${scenario.id ?? 'read-feed'}.json`;
    write(dir, scenario, file);
    await assert.rejects(load(dir), namesFile(file));
    assert.ok(!accepts(schema, scenario), 'the schema accepts it');
  });
}

for (const [name, scenario] of Object.entries(BAD_TO_THE_LOADER)) {
  test(`the loader refuses ${name}`, async (t) => {
    const dir = tempDir(t);
    write(dir, scenario);
    await assert.rejects(load(dir), namesFile(`${scenario.id}.json`));
  });
}

test('the error names the offending key', async (t) => {
  const dir = tempDir(t);
  write(dir, { ...apiScenario(), color: 'red' });
  await assert.rejects(load(dir), /color/);
});

test('an id that is not the file name is refused', async (t) => {
  const dir = tempDir(t);
  write(dir, apiScenario({ id: 'read-feed' }), 'other.json');
  await assert.rejects(load(dir), namesFile('other.json'));
});

test('a second file with the same id is refused', async (t) => {
  const dir = tempDir(t);
  write(dir, apiScenario({ id: 'read-feed' }));
  write(dir, apiScenario({ id: 'read-feed' }), 'second.json');
  await assert.rejects(load(dir), namesFile('second.json'));
});

test('a file that is not JSON is refused by name', async (t) => {
  const dir = tempDir(t);
  writeFileSync(join(dir, 'broken.json'), '{ "id": ');
  await assert.rejects(load(dir), namesFile('broken.json'));
});

test('every file is loaded by default, and only the named ones otherwise', async (t) => {
  const dir = tempDir(t);
  for (const id of ['a', 'b', 'c']) write(dir, apiScenario({ id }));

  const ids = async (...wanted) => (await load(dir, ...wanted)).map(({ id }) => id).sort();

  assert.deepEqual(await ids(), ['a', 'b', 'c']);
  assert.deepEqual(await ids(['c', 'a']), ['a', 'c']);
});

test('asking for a scenario that does not exist is an error that names it', async (t) => {
  const dir = tempDir(t);
  write(dir, apiScenario());
  await assert.rejects(load(dir, ['read-feed', 'no-such-one']), namesFile('no-such-one'));
});

test('the hash is that of the file with LF line endings, whatever the checkout has', async (t) => {
  const text = `${JSON.stringify(apiScenario(), null, 2)}\n`;
  const [lf, crlf] = [tempDir(t), tempDir(t)];
  writeFileSync(join(lf, 'read-feed.json'), text);
  writeFileSync(join(crlf, 'read-feed.json'), text.replaceAll('\n', '\r\n'));

  const expected = createHash('sha256').update(text).digest('hex');
  assert.equal((await load(lf))[0].sha256, expected);
  assert.equal((await load(crlf))[0].sha256, expected);
});
