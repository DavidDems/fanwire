import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { ENDPOINTS, optionsFor } from '../profiles.js';

const fanwire = readFileSync(new URL('../fanwire.js', import.meta.url), 'utf8');

test('public records view is included in the load profile and reports its own metrics', () => {
  assert.equal(ENDPOINTS.filter((endpoint) => endpoint === 'records').length, 1);

  const thresholds = optionsFor('load').thresholds;
  assert.ok(thresholds['http_req_duration{endpoint:records}']);
  assert.ok(thresholds['http_reqs{endpoint:records}']);

  assert.match(fanwire, /records\(\)\s*\{\s*get\('\/events\/records',\s*'records'\);\s*\}/);
  assert.match(fanwire, /records:\s*1/);
});
