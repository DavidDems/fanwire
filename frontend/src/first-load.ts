/**
 * What the inline script of the built `index.html` (`vite.config.ts`) found out
 * and started before the bundle had loaded. Absent on the dev server, where
 * the app does it all itself.
 */

/** The global the script leaves it under. */
export const FIRST_LOAD = "firstLoad";

export interface FirstLoadHost {
  [FIRST_LOAD]?: {
    /** No session was stored when the page loaded. */
    guest: boolean;
    /** A guest's first `GET /feed`, already asked for. */
    feed?: { url: string; answer: Promise<Response> };
  };
}

export function loadedAsGuest(host = globalThis as FirstLoadHost): boolean {
  return !!host[FIRST_LOAD]?.guest;
}

/**
 * The early feed answer, if it is the answer to `request`, or `undefined`.
 *
 * It was asked for without a token, so a request that carries one never gets
 * it. The first request for its address takes it away either way: kept, it
 * would be a stale answer for a later one, such as the read after a sign-out.
 * The method is not compared: `/feed` answers only GET.
 */
export function takeEarlyFeed(
  request: Request,
  host = globalThis as FirstLoadHost,
): Promise<Response> | undefined {
  const early = host[FIRST_LOAD];
  const feed = early?.feed;
  if (feed?.url !== request.url) return undefined;
  delete early?.feed;
  return request.headers.has("Authorization") ? undefined : feed.answer;
}
