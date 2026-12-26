// Names a request by its OpenAPI route template, so that no path with an id is ever recorded.

import { readFile } from 'node:fs/promises';

export const UNMATCHED = 'unmatched';

export async function loadRoutes(openapiPath) {
  const { paths } = JSON.parse(await readFile(openapiPath, 'utf8'));
  return Object.entries(paths).flatMap(([template, operations]) =>
    Object.keys(operations).map((method) => ({
      method: method.toUpperCase(),
      template,
      segments: template.split('/'),
    })),
  );
}

/** The template that a request fits. `path` may have a query and the frontend's /api prefix. */
export function matchRoute(routes, method, path) {
  const segments = path.split('?')[0].replace(/^\/api(?=\/)/, '').split('/');
  const matches = routes.filter((route) => route.method === method && fits(route, segments));
  return matches.sort(literalFirst)[0]?.template ?? UNMATCHED;
}

const isParameter = (segment) => segment.startsWith('{');

function fits(route, segments) {
  return (
    route.segments.length === segments.length &&
    route.segments.every((part, i) =>
      isParameter(part) ? segments[i] !== '' : part === segments[i],
    )
  );
}

/** Orders two matches of one path: the first to have a literal where the other does not wins. */
function literalFirst(a, b) {
  const i = a.segments.findIndex((part, at) => isParameter(part) !== isParameter(b.segments[at]));
  return i === -1 ? 0 : isParameter(a.segments[i]) - isParameter(b.segments[i]);
}
