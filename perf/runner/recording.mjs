// What one iteration did: a setup trace for the requests before the measurement, and the measured
// trace, whose root span is the measurement itself.

import { matchRoute } from './routes.mjs';
import { now, startChild, startRoot, toMs } from './spans.mjs';

export class Recording {
  #routes;
  #setup;
  #measured = null;
  #requests = [];
  #recheck = new Set();

  constructor(scenarioId, routes) {
    this.scenarioId = scenarioId;
    this.#routes = routes;
    this.#setup = startRoot(`${scenarioId} setup`);
  }

  startMeasurement() {
    this.#measured = startRoot(this.scenarioId);
  }

  endMeasurement() {
    this.#measured.end_ns = now();
  }

  /** A new request, or null when the measurement is over and nothing more is recorded. */
  startRequest(method, path) {
    if (this.#measured?.end_ns) return null;
    const route = matchRoute(this.#routes, method, path);
    const span = startChild(this.#current, `${method} ${route}`, {
      'http.request.method': method,
      'http.route': route,
    });
    const measured = this.#measured !== null;
    const request = { span, measured, method, route, status: null, bytes: null };
    this.#requests.push(request);
    return request;
  }

  /** `status` and `bytes` are null when the request ended without them. */
  endRequest(request, { status, bytes }) {
    Object.assign(request, { status, bytes });
    request.span.end_ns = now();
    for (const check of this.#recheck) check();
  }

  /** Whether enough responses of the route succeeded, counted since the measurement started. */
  hasFinished({ route, min_count }) {
    const finished = this.#requests.filter(
      (request) =>
        request.route === route &&
        request.measured === (this.#measured !== null) &&
        request.bytes !== null &&
        request.status < 400,
    );
    return finished.length >= min_count;
  }

  isIdle() {
    return this.#requests.every((request) => request.span.end_ns !== null);
  }

  /** Waits until `condition()` holds, which only the end of a request can change. */
  async until(condition, timeoutMs) {
    if (condition()) return true;
    return new Promise((resolve) => {
      const settle = (result) => {
        clearTimeout(timer);
        this.#recheck.delete(check);
        resolve(result);
      };
      const check = () => condition() && settle(true);
      const timer = setTimeout(settle, timeoutMs, false);
      this.#recheck.add(check);
    });
  }

  /** Ends whatever is still open. A sample that never reached its measurement reports the setup. */
  finish() {
    const completed = Boolean(this.#measured?.end_ns);
    const root = this.#current;
    const end = now();
    root.end_ns ??= end;
    if (!completed) root.status = 'error';
    for (const request of this.#requests) {
      const { span, status, bytes } = request;
      span.end_ns ??= end;
      if (status !== null) span.attributes['http.response.status_code'] = status;
      if (bytes === null || status >= 400) span.status = 'error';
    }

    const spans = this.#requests.map((request) => request.span);
    const setupEnds = this.#requests.filter((r) => !r.measured).map((r) => r.span.end_ns);
    if (root !== this.#setup && setupEnds.length > 0) {
      this.#setup.end_ns = Math.max(root.start_ns, ...setupEnds);
      spans.unshift(this.#setup);
    }
    return {
      sample: {
        completed,
        duration_ms: toMs(root.end_ns - root.start_ns),
        trace_id: root.trace_id,
        requests: this.#requests.map(describe),
      },
      spans: [root, ...spans],
    };
  }

  /** The root that a request belongs to at this moment. */
  get #current() {
    return this.#measured ?? this.#setup;
  }
}

function describe({ span, measured, method, route, status, bytes }) {
  return {
    trace_id: span.trace_id,
    span_id: span.span_id,
    method,
    route,
    status,
    duration_ms: toMs(span.end_ns - span.start_ns),
    response_bytes: bytes,
    measured,
  };
}
