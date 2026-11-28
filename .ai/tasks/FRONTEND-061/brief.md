# FRONTEND-061: predictions types, `features/predictions/api.ts` and the 404 switch

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

First unit of track 42 (`wiki/GeneralContext/Prompts/42-predictions-4-pick-ui.md`,
deliverable 1). Every later predictions screen (062 forecast, 063 record page,
064 pick control, then track 43) reads the API through one module, and every
one of them must vanish while `PREDICTIONS_ENABLED` is off, because production
stays exactly as it is until `INFRA-012`. This unit builds that layer and the
test kit, and changes no page.

## Where the contract comes from

`PREDICTIONS-001` fixes the routes and schemas (brief `39-predictions-data.md`
"API contract", then `wiki/CodeContext/Modules/0x09-predictions.md`). Every
route is under `/predictions`, always in the OpenAPI schema, and answers 404
while the flag is off. Guests can read but not pick.

**Generated types.** `npm run gen:api-types` is
`openapi-typescript ../backend/openapi.json -o src/api/schema.d.ts`
(`frontend/package.json`). CI's `openapi-drift` job
(`.github/workflows/test-agent.yml:328`) regenerates both files and fails on
drift, so `PREDICTIONS-001` must already have committed the regenerated
`schema.d.ts`. Run the script anyway; commit `schema.d.ts` only if it changed
(the way `FRONTEND-050` did).

**Names.** The schema names are whatever `PREDICTIONS-001` chose. Read them
from `backend/openapi.json` at the start and alias them in `api.ts` under the
stable local names `PredictionGame`, `PredictionPick`, `PickSide` and
`ModelRecord`, so later units never spell a schema name. The UI needs these
fields (contract names; if 001 named one differently, use 001's name and say so
in `0x08l`):

- per game: `nba_game_id`, `lock_at` (an aware timestamp), `state`
  (`open`/`locked`/`settled`/`void`), `our_prediction`
  (`{model_key, home_win_prob, expected_margin, computed_at}` or null),
  `points_if_correct` (`{home, away}`), `my_pick` (or null);
- `my_pick`: the side (`home`/`away`), `status` (`open`/`won`/`lost`/`void`)
  and `points_if_correct`;
- the model: `{key, name, description, backtest, live}`, `backtest` with
  `first_season`, `last_season`, `games`, `accuracy`, `brier`, `calibration`
  (bins: low, high, n, mean forecast, observed); `live` with `since`, `games`,
  `accuracy`, `brier`, `calibration`. Both null until track 41.

`home_win_prob` is `numeric(5,4)`. If the schema types it as a string
(Pydantic's `Decimal`), the components that read it (062) convert with
`Number`; this unit only passes it through.

## Design

- **Pattern: `api/schedule.ts` and `features/games/api.ts`.** Every request
  goes through `apiClient` (`src/api/client.ts`), every type is an alias of the
  generated schema, and the GETs use `ok()` (`src/api/ok.ts`) for the
  non-404 failure. `fetchGame` (`features/games/api.ts:24`) is the 404-is-null
  model; `fetchSchedule` checks the status explicitly because the generated
  contract lists only 200 and 422.
- **One read per visible day.** The Schedule page shows 1, 3 or 5 day cells
  (`features/schedule/SchedulePage.tsx`). `fetchPredictionDay(day)` asks for
  exactly that day (`date_from = date_to = day`, Eastern dates as the schedule
  stores them), so moving one day reads one new day and the others come from
  the cache. A whole season per read would be about 1,300 games of per-viewer
  data on every focus.
- **Keys.** Under one root, `["predictions"]`:
  - `games()` = `["predictions", "games"]`, the prefix a pick invalidates;
  - `day(day)` = `[..."games", "day", day]`;
  - `game(id)` = `[..."games", "one", id]` (the game page's frozen forecast);
  - `model()` = `["predictions", "model"]`.

  No key carries the viewer, as no feed key does. `useSignOut` resets every
  query (`auth/account.ts:153`). Sign-in resets nothing, so the game reads
  are `staleTime` 0: a page mounted after sign-in reads again and shows the
  viewer's pick. The model changes once a day: 5 minutes.
- **The 404 switch (the rule every predictions component follows).** A
  fetcher answers `null` for a 404. A component that shows a forecast or a pick
  renders **nothing** while its query is pending, when it is `null` and when
  it failed: no skeleton, no alert. A skeleton would flash and vanish on every
  production card while the flag is off, and a failed forecast must not break
  the schedule. Two exceptions, owned by later units:
  - the record page (063) renders the app's not-found view on `null`, and an
    `InlineAlert` with Retry on a failure;
  - the pick control's own write failures (064) show inline.

  Write this rule into `0x08l` so 062–064 and track 43 cite it.
- **Writes.** `savePick`/`removePick` map refusals to
  `PickRefused.reason`: 409 `{"detail": "pick_locked"}` → `"started"`,
  429 → `"rate_limited"`, 404 → `"unknown_game"`, anything else (a network
  failure included) → `"failed"`. The UI copy is 064's; the error never
  carries the server's text (the pattern of `features/feed/PostAction.tsx`'s
  `onError`). Guests never call them (064 shows "Sign in to pick").
- **Invalidation.** `invalidateAfterPick(queryClient)` invalidates the
  `games()` prefix: at most five day entries and one game entry are active, so
  a prefix refetch is a handful of reads. It does not touch `model()`. The
  optimistic display is 064's.

## The test kit (`src/test/predictions.ts`)

The test agent owns `src/test/**`; the code agent may not write it
(`.ai/policy.json`, `code_agent.deny`). Mirror `src/test/schedule.ts`:
typed fixtures, a stub factory that records each request (path params and
query) and can be switched to fail. Key the fixtures on the schedule kit's
games so later units can render them together:

- `NOV_7_EVENING` (`nba_game_id` 22600152, Raptors at Celtics, 7:30 PM, open);
- `NOV_9_LATE` (22600170);
- `NOV_7_FINAL` (22600151, settled);
- `NOV_7_TIME_TBD` (22600150, its lock at 00:00 Eastern);
- the game page's `testGameDetail()` (`nba_game_id` 22300417, `src/test/games.ts`).

Use probabilities that are not round (0.6449, 0.3551, 0.645), points that
differ by side (10 and 16), and `lock_at` values in both EST and EDT, so a
later unit that hard-codes a number or reads the local zone fails.

`src/test/server.ts`'s default `handlers` gain one
`http.all("*/predictions/*", ...)` answering 404 `{"detail": "Not Found"}`.
Its comment says why: once 062 makes the schedule and the game page read
predictions, every existing test that renders them would meet an unhandled
request (`onUnhandledFrame: "error"`), and the flag-off 404 is production's
real answer. Tests that want data install a stub with `server.use`.

## Tests (`features/predictions/api.test.ts`)

Through msw, never mocking `apiClient` (`src/test/server.ts`):

- each fetcher's path and query (the stub records them), and its body;
- 404 → `null`, 500 → rejects, for all three reads;
- `savePick` sends `{"side": "home"}` and the `Authorization` header when a
  token provider is set (`setTokenProvider`, as `api/client.test.ts` does);
  each status → its `reason`;
- `removePick` 204 resolves, 409 → `"started"`;
- the keys, literally;
- `invalidateAfterPick`: seed a `createTestQueryClient()` with a day, a game
  and the model entry, call it, read `getQueryState(key).isInvalidated`;
- an unconfigured predictions read answers 404 (the default handler).

`predictions-isolation.test.ts` copies `features/games/games-isolation.test.ts`'s
helpers (`importSpecifiers`, `withoutComments`, a vacuity guard). 062 extends it
with who may import predictions.

## Traps

- **Don't mock the client.** msw at the network is the rule
  (`src/test/server.ts` header).
- `openapi-fetch` returns `{ data, error, response }`; the 404 check reads
  `response.status`, before `ok()`.
- A `DELETE` 204 has no body: don't call `ok()` on it.
- `src/test/server.ts` is shared: add the one handler, change nothing else.
- Roles: tests and `src/test/**` are `test_agent`; `api.ts` and
  `schema.d.ts` are `code_agent`; the module docs are `context_maintainer`.
  Guard-check each commit by its role.
- Run the frontend suite alone: beside the others it flakes.

## Browser rows (ADR 0022)

None of its own: no page changes. The PR body says so and reports every row of
`verification-browser.md`'s checklist as "n/a, no UI change". One check is
still worth doing: with `backend-dev` up and the flag off, `/schedule` and a
game page make no `/predictions` request yet (the network panel).

## Director follow-ups

- Fold this unit into `BASE` only if it declared a budget file.
- `wiki/GeneralContext/index.md`: nothing (0x08's Parts list is the worker's).
