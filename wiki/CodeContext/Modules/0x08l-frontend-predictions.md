---
type: reference
---

# 0x08l — Frontend: predictions

**Agent-facing.** Part of [[0x08-frontend]] (index, cross-cutting contracts).
The API it reads is [[0x09-predictions]] (routes, schemas, the switch).

## The data layer (`FRONTEND-061`)

`features/predictions/api.ts` is the one module that talks to `/predictions`.
Every request goes through `apiClient` (`api/client.ts`), and every type is an
alias of the generated schema (`api/schema.d.ts`):

| Alias | Schema |
|---|---|
| `PredictionGame` | `PredictionGameOut`: one game of `GET /predictions/games` |
| `PredictionPick` | `PickOut`: its `my_pick` |
| `PickSide` | `PickIn["side"]`: `"home"` or `"away"` |
| `ModelRecord` | `PredictionModelOut`: `GET /predictions/model` |

Later units use these names and never spell a schema name.

**Reads.**
- `fetchPredictionDay(day)` sends one `GET /predictions/games` with
  `season`, `date_from = date_to = day` and nothing else, and returns the
  day's games. One read per visible schedule day, so moving a day reads one
  new day. `season` (required by the route) is computed from the
  `YYYY-MM-DD` text itself, a season starting 1 August, never through `Date`,
  so the browser's zone can't move it.
- `fetchPredictionGame(nbaGameId)` and `fetchModelRecord()`.

**Keys**, under `PREDICTIONS_KEY_ROOT` = `["predictions"]`:
- `games()` = `["predictions", "games"]`, the prefix a pick invalidates;
- `day(day)` = `[..., "games", "day", day]`;
- `game(id)` = `[..., "games", "one", id]`;
- `model()` = `["predictions", "model"]`.

No key carries the viewer: sign-out resets every query (`useSignOut`), and the
two game reads (`predictionDayQuery`, `predictionGameQuery`) have `staleTime`
0, so a page mounted after sign-in reads the viewer's pick. `modelRecordQuery`
is fresh for 5 minutes.

## The 404 switch (every predictions component follows it)

Every predictions route answers 404 while `PREDICTIONS_ENABLED` is off. Each
fetcher answers **`null` for a 404** and throws on any other failure, so a
404 is never retried.

A component that shows a forecast or a pick renders **nothing** while its
query is pending, when it is `null` and when it failed: no skeleton, no alert.
A skeleton would flash and vanish on every production card while the flag is
off, and a failed forecast must not break the schedule. Two exceptions:
- the record page renders the app's not-found view on `null`, and an
  `InlineAlert` with Retry on a failure (`FRONTEND-063`);
- the pick control shows its own write failures inline (`FRONTEND-064`).

## Writes and their refusals

`savePick(nbaGameId, side)` (`PUT /predictions/picks/{id}`, body `{side}`)
resolves to the saved pick; `removePick(nbaGameId)` (`DELETE`) resolves on
204. Both reject with `PickRefused` (an `Error`), whose `reason` is:

| Answer | `reason` |
|---|---|
| 409 `pick_locked` | `started` |
| 429 | `rate_limited` |
| 404 | `unknown_game` |
| anything else (409 `teams_not_decided`, 401, 422, 5xx, a network failure) | `failed` |

`PickRefused` never carries the server's text; the UI owns the copy.
`invalidateAfterPick(queryClient)` invalidates the `games()` prefix (day and
game entries) and leaves `model()` alone. The optimistic display is
`FRONTEND-064`'s.

## Tests

- `src/test/predictions.ts` is the msw kit: fixtures for every state (open,
  locked, settled, void, no forecast), keyed on the schedule kit's games
  (22600152, 22600170, 22600151, 22600150) and the game page's 22300417, with
  non-round probabilities, side-dependent points and locks in EST and EDT;
  three model records (both sections, all null, a 99-game live record); and
  stubs for the three reads and the two writes that record each request and
  can answer 404, 409, 429 or 500 or drop the connection.
- `src/test/server.ts`'s default handlers answer every `*/predictions/*`
  request 404 `{"detail": "Not Found"}`, production's answer while the flag
  is off. A test that wants data installs a stub with `server.use`.
- `predictions-isolation.test.ts` proves from disk that `features/predictions`
  imports no other feature and does its HTTP through `apiClient` only.
