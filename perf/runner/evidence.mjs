// Writes what a run found, and checks that the scenarios did what they say.

import { mkdir, writeFile } from 'node:fs/promises';
import { dirname, join } from 'node:path';

const SCENARIO_KEYS = [
  'id',
  'version',
  'sha256',
  'kind',
  'auth',
  'cache',
  'network',
  'iterations',
  'warmup',
  'expect_routes',
];

/** Writes run.json and spans.jsonl into `dir`, which must not exist yet. */
export async function writeEvidence(dir, { meta, scenarios, samples, spans, statements }) {
  await mkdir(dirname(dir), { recursive: true });
  await mkdir(dir);
  const run = {
    schema: 1,
    meta,
    scenarios: scenarios.map((scenario) =>
      Object.fromEntries(SCENARIO_KEYS.map((key) => [key, scenario[key]])),
    ),
    samples,
    statements,
  };
  const lines = spans.map((span) => `${JSON.stringify(span)}\n`);
  await writeFile(join(dir, 'spans.jsonl'), lines.join(''));
  await writeFile(join(dir, 'run.json'), `${JSON.stringify(run, null, 2)}\n`);
}

/** One message for each expected route that was not requested, or that the backend never served. */
export function checkExpectedRoutes(scenarios, samples, spans) {
  const served = new Set(
    spans
      .filter((span) => span.clock === 'backend')
      .map((span) => key(span.trace_id, span.parent_id, span.attributes['http.route'])),
  );
  return scenarios.flatMap(({ id, expect_routes }) => {
    const requests = samples
      .filter((sample) => sample.scenario === id)
      .flatMap((sample) => sample.requests);
    return expect_routes.flatMap((route) => {
      const found = requests.filter((request) => request.route === route);
      if (found.length === 0) return `scenario ${id}: ${route} was never requested`;
      return found.some((request) => served.has(key(request.trace_id, request.span_id, route)))
        ? []
        : `scenario ${id}: the backend recorded no server span for ${route}`;
    });
  });
}

const key = (...parts) => parts.join(' ');
