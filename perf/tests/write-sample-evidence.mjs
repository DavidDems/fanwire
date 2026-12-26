// Writes the evidence of a small API run to the directory given as argument, for
// test_runner_evidence.py. One of its three iterations hangs until the timeout,
// and each makes one request before the measurement starts.

import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { runApiScenario } from '../runner/api.mjs';
import { writeEvidence } from '../runner/evidence.mjs';
import { loadRoutes } from '../runner/routes.mjs';
import { apiScenario, get, startServer, writeOpenapi } from './support.mjs';

const cleanups = [];
const lifetime = { after: (cleanup) => cleanups.push(cleanup) };
const work = mkdtempSync(join(tmpdir(), 'perf-004-'));
try {
  let threads = 0;
  const server = await startServer(lifetime, ({ path }) =>
    path === '/feed/thread/7' && ++threads === 2 ? { hang: 'headers' } : { delay: 20 },
  );
  const scenario = apiScenario({
    steps: [get('/feed'), get('/feed/thread/7', { measure: true })],
    complete_when: { route: '/feed/thread/{post_id}', min_count: 1 },
    expect_routes: ['/feed', '/feed/thread/{post_id}'],
  });
  const { samples, spans } = await runApiScenario(scenario, {
    baseUrl: server.baseUrl,
    routes: await loadRoutes(writeOpenapi(work)),
    iterations: 3,
    warmup: 0,
    timeoutMs: 400,
  });
  await writeEvidence(process.argv[2], {
    meta: { commit: 'c0ffee' },
    scenarios: [{ ...scenario, sha256: 'd'.repeat(64) }],
    samples,
    spans: [...spans, ...server.spans],
    statements: [],
  });
} finally {
  for (const cleanup of cleanups) await cleanup();
  rmSync(work, { recursive: true, force: true });
}
