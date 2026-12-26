// The runner's own spans, in the format that perf/analysis/traces.py reads.

import { randomBytes } from 'node:crypto';

/**
 * Raise this when a change alters what a number in the evidence means, here or in
 * backend/app/perf_tracing.py. Runs with different versions are not compared.
 */
export const INSTRUMENTATION_VERSION = 1;

/**
 * Nanoseconds since 1970 on a clock that never goes back. A number holds them to the nearest
 * 256 ns.
 */
export function now() {
  return Math.round((performance.timeOrigin + performance.now()) * 1e6);
}

export const toMs = (nanoseconds) => Math.round(nanoseconds / 1e3) / 1e3;

export function startRoot(name) {
  return start(randomBytes(16).toString('hex'), null, name);
}

export function startChild(parent, name, attributes) {
  return start(parent.trace_id, parent.span_id, name, attributes);
}

function start(trace_id, parent_id, name, attributes = {}) {
  return {
    trace_id,
    span_id: randomBytes(8).toString('hex'),
    parent_id,
    name,
    clock: 'runner',
    start_ns: now(),
    end_ns: null,
    status: 'ok',
    attributes,
  };
}

/** The W3C header that makes the receiver's span a child of this one. */
export function traceparent(span) {
  return `00-${span.trace_id}-${span.span_id}-01`;
}
