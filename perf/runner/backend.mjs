// Reads what the traced backend left behind: its spans, and whether it lost any.

import { compose } from './command.mjs';

// Logged by backend/app/perf_tracing.py, once per process.
const EXPORT_FAILURE = 'perf trace export failed';

/**
 * The backend's spans that belong to one of the runner's traces. The others come from the health
 * check, the warm-up and the like, whose own roots are not in the evidence.
 */
export async function readBackendSpans(runnerSpans) {
  const traceIds = new Set(runnerSpans.map((span) => span.trace_id));
  // The files stay in the container, since Docker Desktop's mounts would slow the backend down.
  const lines = await compose([
    'exec', '-T', 'backend-perf', 'sh', '-c', 'cat "$PERF_TRACE_DIR"/spans-*.jsonl',
  ]);
  return lines
    .split('\n')
    .filter(Boolean)
    .map((line) => JSON.parse(line))
    .filter((span) => traceIds.has(span.trace_id));
}

export async function lostSpans() {
  const logs = await compose(['logs', '--no-color', '--no-log-prefix', 'backend-perf']);
  return logs.includes(EXPORT_FAILURE);
}
