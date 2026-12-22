import { HttpResponse, http, type RequestHandler } from "msw";
import { setupServer } from "msw/node";

import type { paths } from "../api/schema";

/**
 * The shared msw server. Tests mock the *network*, never the client, so every
 * test exercises the real generated `openapi-fetch` client, middleware and all.
 *
 * `setupTests.ts` starts this with `onUnhandledFrame: "error"` — a request
 * nobody wrote a handler for is a test failure, not a silent pass.
 */

/** The `get` operation the generated schema declares for `Path`. */
type GetOperation<Path extends keyof paths> = paths[Path] extends { get: infer Operation }
  ? Operation
  : never;

/**
 * The 200 `application/json` body of a GET, taken from the generated schema —
 * so a handler that returns the wrong shape is a typecheck failure rather than
 * a test that passes against a body the backend never sends.
 */
export type GetResponseBody<Path extends keyof paths> =
  GetOperation<Path> extends {
    responses: { 200: { content: { "application/json": infer Body } } };
  }
    ? Body
    : never;

/**
 * Defaults only — anything a test actually asserts on belongs in that test, via
 * `server.use`. `/health` is here because it is true of every environment and
 * costs nothing.
 */
export const handlers: RequestHandler[] = [
  http.get("*/health", () => HttpResponse.json<GetResponseBody<"/health">>({ status: "ok" })),
  // FRONTEND-061: every predictions route answers 404 {"detail": "Not Found"}
  // while PREDICTIONS_ENABLED is off, which is production's real answer. Once
  // the schedule and the game page read predictions (FRONTEND-062), every
  // existing test that renders them would otherwise meet an unhandled request
  // (`onUnhandledFrame: "error"`). A test that wants data installs a stub from
  // `./predictions` with `server.use`, which wins over this default.
  http.all("*/predictions/*", () => HttpResponse.json({ detail: "Not Found" }, { status: 404 })),
  // FRONTEND-083: the player page, the standings and the model record page
  // read the Fanwire Rating (`/ratings/*`); a test about something else sees
  // "no rating" (a 404, which every reader treats as none) rather than an
  // unhandled request. A test about ratings installs a stub from
  // `./ratings` (or `ratingsStub` in `./stats`) with `server.use`, which wins.
  http.all("*/ratings/*", () => HttpResponse.json({ detail: "Not Found" }, { status: 404 })),
  // FRONTEND-079: `/search?q=` reads `GET /events/players` for its Players
  // section, so every existing test that renders the page sees no players
  // rather than an unhandled request. A test about players installs
  // `playersStub` from `./stats` with `server.use`, which wins.
  http.get("*/events/players", () =>
    HttpResponse.json<GetResponseBody<"/events/players">>([]),
  ),
  // Every profile reads its user's posts; a test about something else on the
  // page sees a user with none. `features/profile/profile-posts.test.tsx`
  // installs real pages with `server.use`.
  http.get("*/feed/user/:user_id", () =>
    HttpResponse.json<GetResponseBody<"/feed/user/{user_id}">>({ items: [], next_before_id: null }),
  ),
];

export const server = setupServer(...handlers);
