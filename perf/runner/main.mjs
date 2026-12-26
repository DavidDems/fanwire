// Runs scenarios against the stack that perf/measure.ps1 has started, and writes the evidence.
// With --check it only finds out whether that could work, before anything is started.

import { existsSync } from 'node:fs';
import { readFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseArgs } from 'node:util';

import { buildFrontend, CLIENT_ID, startPreview } from '../browser/frontend.mjs';
import { runBrowserScenario } from '../browser/run.mjs';
import { runApiScenario } from './api.mjs';
import { lostSpans, readBackendSpans } from './backend.mjs';
import { REPO } from './command.mjs';
import { prepareDatabase, readStatements, resetStatements } from './database.mjs';
import { checkExpectedRoutes, writeEvidence } from './evidence.mjs';
import { readMeta } from './meta.mjs';
import { loadRoutes } from './routes.mjs';
import { loadScenarios } from './scenarios.mjs';

const ITERATION_TIMEOUT_MS = 30_000;

const inRepo = (path) => fileURLToPath(new URL(path, REPO));

const { values: args } = parseArgs({
  options: {
    check: { type: 'boolean', default: false },
    scenarios: { type: 'string', default: '' },
    'scenario-dir': { type: 'string', default: inRepo('perf/scenarios') },
    iterations: { type: 'string' },
    out: { type: 'string' },
    port: { type: 'string' },
  },
});

try {
  process.exitCode = (await main()) ? 0 : 1;
} catch (error) {
  console.error(`ERROR: ${error.message}`);
  process.exitCode = 1;
}

/** Whether everything went well. */
async function main() {
  const ids = args.scenarios ? args.scenarios.split(',').map((id) => id.trim()) : undefined;
  const scenarios = await loadScenarios(args['scenario-dir'], ids);
  if (args.out && existsSync(args.out)) throw new Error(`${args.out} exists already`);
  if (args.check) return true;

  if (args.iterations) {
    for (const scenario of scenarios) scenario.iterations = Number(args.iterations);
  }
  const meta = await readMeta();
  const result = await runAll(scenarios);
  const spans = [...result.spans, ...(await readBackendSpans(result.spans))];
  const problems = [
    ...result.problems,
    ...checkExpectedRoutes(scenarios, result.samples, spans),
    ...((await lostSpans()) ? ['the backend could not write all of its spans'] : []),
  ];

  const out = resolve(args.out ?? defaultOut(meta));
  await writeEvidence(out, { ...result, meta, scenarios, spans });
  console.log(`evidence: ${out}`);
  for (const problem of problems) console.error(`FAILED: ${problem}`);
  return problems.length === 0;
}

function defaultOut({ started_at, commit }) {
  const name = `${started_at.replace(/[-:]/g, '')}-${commit?.slice(0, 7) ?? 'unknown'}`;
  return inRepo(`perf/results/runs/${name}`);
}

/** Runs every scenario. One that breaks is a problem of the run and does not stop the others. */
async function runAll(scenarios) {
  const all = { samples: [], spans: [], statements: [], problems: [] };
  await prepareDatabase();
  const common = {
    routes: await loadRoutes(inRepo('backend/openapi.json')),
    token: JSON.parse(await readFile(inRepo('perf/results/tokens.json'), 'utf8'))[0],
    clientId: CLIENT_ID,
    timeoutMs: ITERATION_TIMEOUT_MS,
    onWarm: resetStatements,
  };
  const preview = scenarios.some(({ kind }) => kind === 'browser') ? await servePages() : null;
  try {
    for (const scenario of scenarios) {
      const { id, kind, iterations, warmup } = scenario;
      const [run, baseUrl] =
        kind === 'browser'
          ? [runBrowserScenario, preview.baseUrl]
          : [runApiScenario, `http://localhost:${args.port}`];
      try {
        const result = await run(scenario, { ...common, baseUrl, iterations, warmup });
        all.samples.push(...result.samples);
        all.spans.push(...result.spans);
        all.problems.push(...result.failures.map((failure) => `scenario ${id}, ${failure}`));
        const statements = await readStatements();
        all.statements.push(...statements.map((entry) => ({ scenario: id, ...entry })));
        console.log(summary(id, result.samples));
      } catch (error) {
        all.problems.push(`scenario ${id}: ${error.message}`);
      }
    }
  } finally {
    preview?.stop();
  }
  return all;
}

async function servePages() {
  console.log('building the frontend');
  await buildFrontend();
  return startPreview(args.port);
}

function summary(id, samples) {
  const durations = samples
    .filter((sample) => sample.completed)
    .map((sample) => sample.duration_ms)
    .sort((a, b) => a - b);
  // The nearest rank, as in perf/analysis/aggregate.py.
  const median = durations[Math.ceil(durations.length / 2) - 1];
  const timing = durations.length > 0 ? `, median ${median.toFixed(1)} ms` : '';
  return `${id}: ${durations.length} of ${samples.length} completed${timing}`;
}
