// `{name}` in a scenario's texts, and the values that a scenario reads before it starts.

import { localUrl } from './hosts.mjs';

const RUN = Date.now().toString(36);
let uniqueCount = 0;

/** A copy of `value` in which every `{name}` inside a text is replaced. */
export function substitute(value, vars) {
  if (typeof value === 'string') {
    return value.replace(/\{(\w+)\}/g, (_, name) => {
      if (name === 'unique') return `${RUN}-${++uniqueCount}`;
      if (!Object.hasOwn(vars, name)) throw new Error(`there is no variable named "${name}"`);
      return vars[name];
    });
  }
  if (Array.isArray(value)) return value.map((item) => substitute(item, vars));
  if (typeof value === 'object' && value !== null) {
    return Object.fromEntries(
      Object.entries(value).map(([key, item]) => [key, substitute(item, vars)]),
    );
  }
  return value;
}

/** Reads each of the scenario's `vars` with one GET that is not measured. */
export async function readVars(scenario, { baseUrl, token, timeoutMs, fetch = globalThis.fetch }) {
  const vars = {};
  for (const [name, { path, value }] of Object.entries(scenario.vars)) {
    const response = await fetch(localUrl(baseUrl, path), {
      headers: authHeaders(scenario, token),
      redirect: 'manual',
      signal: AbortSignal.timeout(timeoutMs),
    });
    if (response.status !== 200) {
      throw new Error(`variable ${name}: the server answered ${response.status}`);
    }
    const found = valueAt(await response.json(), value);
    if (!['string', 'number'].includes(typeof found)) {
      throw new Error(`variable ${name}: the response has no text or number at "${value}"`);
    }
    vars[name] = found;
  }
  return vars;
}

/** The value at a dotted path such as `items.0.id`, or undefined. */
function valueAt(node, path) {
  for (const key of path.split('.')) {
    if (!Object.hasOwn(Object(node), key)) return undefined;
    node = node[key];
  }
  return node;
}

export function authHeaders(scenario, token) {
  return scenario.auth === 'user' ? { authorization: `Bearer ${token}` } : {};
}
