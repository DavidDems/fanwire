// Runs an `api` scenario: its requests one after the other, from this process.

import { assertLocal, localUrl } from './hosts.mjs';
import { IterationFailed, runIterations, runSteps } from './iterations.mjs';
import { Recording } from './recording.mjs';
import { traceparent } from './spans.mjs';
import { authHeaders, readVars } from './vars.mjs';

export async function runApiScenario(scenario, options) {
  const { baseUrl, routes, token, timeoutMs, fetch = globalThis.fetch } = options;
  assertLocal(baseUrl);
  const vars = await readVars(scenario, { baseUrl, token, timeoutMs, fetch });

  return runIterations(scenario, options, async () => {
    const recording = new Recording(scenario.id, routes);
    const signal = AbortSignal.timeout(timeoutMs);

    const act = async ({ request: { method, path, body, status: expected } }) => {
      const request = recording.startRequest(method, path);
      const headers = { ...authHeaders(scenario, token), traceparent: traceparent(request.span) };
      if (body !== undefined) headers['content-type'] = 'application/json';
      let status = null;
      let bytes = null;
      try {
        const response = await fetch(localUrl(baseUrl, path), {
          method,
          headers,
          body: JSON.stringify(body),
          // A redirect is an answer to record, and must not lead to another host.
          redirect: 'manual',
          signal,
        });
        status = response.status;
        bytes = (await response.arrayBuffer()).byteLength;
      } finally {
        recording.endRequest(request, { status, bytes });
      }
      if (status !== expected) {
        throw new IterationFailed(`${request.route} answered ${status} instead of ${expected}`);
      }
    };

    const failure = await runSteps(scenario, vars, recording, {
      act,
      // Every request has ended when its step has, so waiting would change nothing.
      reach: async (condition) => recording.hasFinished(condition),
    });
    const { sample, spans } = recording.finish();
    return { sample: { ...sample, page: null }, spans, failure };
  });
}
