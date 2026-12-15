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

## Availability and the navigation (`FRONTEND-065`)

`features/predictions/available.ts` owns the model read: the key
`["predictions", "model"]` and `fetchModelRecord` (`api.ts` re-exports
them), and `usePredictionsAvailable()`, true only once that read answered a
record. The shell is in the entry and `api.ts` must stay out of it
(`schedule-lazy.test.ts`), hence the separate module. The shell and the
record page share one cache entry, so one request per app load (the shell's
query never goes stale and is never retried).

Until it answers 200 (pending, 404 or a failure), the nav and header are
exactly as before. Once available (ADR 0040 item 15, ADR 0048 item 3):
- the one `<nav aria-label="Primary">` is, in DOM order, Home, Schedule,
  Rankings (`TrophyIcon`, `/rankings`), Stats, Search, Notifications, Sign
  out; no CSS reorders it;
- below 40em the bar shows Home, Schedule, Rankings, Stats and Sign out:
  the nav's Search and Notifications carry `sidebarOnly`;
- the header's end holds the Search icon link, then a Notifications icon
  link (`BellIcon`, hidden label, `--target-min` square), then the Account
  menu or Sign in; both icon links are hidden from 40em, so a reader meets
  one of each at every width. No unread badge: the API has no read state.

Request-count tests leave out exactly the shell's one model read.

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

**Stats' Elo** (`FRONTEND-080`) reads `GET /predictions/seasons/{season}/ratings`
through `api/ratings.ts` (`useTeamRatings`, key `["predictions", "ratings",
season]`), not this feature: `components/stats-nav/` may import nothing under
`features/`. It follows the switch (404 → `null` → no Elo column) but does
not wait on the availability read, so with predictions off a season level
sends one request that answers 404.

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

## Our prediction (`FRONTEND-062`)

ADR 0039 (honesty), ADR 0040 items 10 and 12 (no margin; text, then bar,
then link), ADR 0016 (no team colours).

- **Rounding** (`figures.ts` `splitPercent`, through `wholePercent`): `home_win_prob` has 4 places,
  so it is whole basis points; the home share rounds half up from them
  (0.6449 is 64, 0.645 is 65), clamped to 1..99, and away is `100 - home`,
  so the two always sum to 100. `percentText` puts U+00A0 before `%`.
- **The favourite** is the larger share, the home team at 50/50; the lines
  show its figure. Visible lines use abbreviations ("BOS 64 %"); the "We
  gave" line on the game page and every accessible name use the full team
  name ("Our prediction: Boston Celtics 64 percent, Toronto Raptors 36
  percent"), named through a visually hidden span that labels a
  `role="group"`, with the abbreviated line `aria-hidden`.
- **Game page** (`GameForecast`, settled games only): "We gave Phoenix Suns
  64 %", then the group: "PHX 64 % [bar] 36 % TOR" (away left, as the
  heading reads), then "How accurate is this?" to `/predictions/model`. No
  visible "Our prediction" label (`FRONTEND-074`, UI review F19): the hidden
  sentence still names the group.
- **The bar** is `aria-hidden`, two parts sized by inline `inline-size`:
  home `--color-text`, away `--color-border-strong`, a 2 px gap. Forced
  colours: `forced-color-adjust: none`, home `CanvasText`, away `Canvas`
  outlined in `CanvasText`.
- **Schedule cards** (`schedule.tsx`): `UpcomingPrediction` (open or locked)
  and `FinalPrediction` (settled), passed as `GameCard`'s `footer`
  ([[0x08h-frontend-search-games]]).
- **Copy rule:** no "tip", "lock", "odds" or "bet" in the forecast's own
  copy, and `expected_margin` is never shown.
- **The featured model only.** `our_prediction` is the featured model's, so
  when it changes (in dev, `dev-fixture` to `elo-mov-1`) earlier games lose
  their "We gave" line.
- **Bundle:** both lazy pages share a new chunk, `Forecast.module`, and its
  stylesheet; nothing predictions is in the entry (`schedule-lazy.test.ts`).

## The pick control (`FRONTEND-064`)

`PickControl.tsx`, in the Schedule page's upcoming card under the forecast
line (outside its group), and the pick lines of final and void cards (ADR
0040 items 13–14, ADR 0048 items 1–2, ADR 0049 item 4). Every state comes
from the API's `state` and `my_pick`, never the clock. **It doesn't need a
forecast:** until track 41 production has none, and every pick is worth 10.

- **Who sees it** (`useAccount()`): an `active` member gets the control; a
  guest gets "Sign in to pick" (to `/sign-in`, `state.from` the page) while
  the game is open; loading, deactivated, no-profile and unavailable
  accounts see the forecast only.
- **Open:** a `radiogroup` "Pick the winner", two `role="radio"` buttons,
  away then home, reading "TOR +16" (`points_if_correct`), named "TOR +16:
  pick Toronto Raptors, 16 points if correct" (the name starts with the
  visible text, A14). "Locks 7:30 PM ET" (`lock_at` in America/New_York,
  U+202F made a space), and `Button` ghost sm "Remove pick" when picked,
  which moves focus to the first radio.
- **Locked:** both radios disabled, the pick still checked, `Badge`
  neutral "Locked". **Settled** (in the final card's link): "You picked
  BOS" and "Locked" (not yet settled), outline "Won +14" or neutral
  "Lost". **Void** with a pick: neutral "Postponed, not counted". No pick on
  a settled or void game: nothing.
- **What fans picked** (locked and settled, any viewer; `communityText`,
  FRONTEND-075): from 10 picks "64 % of 52 fans picked BOS" or "52 fans
  split 50–50" (`communitySplit`); under 10 the larger side's count,
  `Math.round(picks × share)`: "2 fans picked BOS", "1 fan picked BOS",
  "2 fans split 1–1"; nothing with no community or no picks.
- **Keyboard** (ARIA radio group): one tab stop, on the checked radio or
  the first; arrows move and choose, wrapping; Space and Enter choose.
- **Writes:** one `useMutation` (`side`, `null` removes, plus a captured
  session guard), `scope`
  `pick-<nba_game_id>` so one game's writes run in order. The checked side
  is the pending write's, else `my_pick`'s, so a failure rolls back with no
  snapshot. A retired session's queued action starts no request; its late
  completion starts no invalidation. Current-session `onSettled` returns
  `invalidateAfterPick`. Refusals, in an
  `InlineAlert` cleared by the next choice: 409 "This game has started"
  (the refetch turns the card locked), 429 `RATE_LIMITED_MESSAGE`, else
  "Your pick could not be saved. Try again."
- **Look:** each radio `--target-min` tall; checked is a 2 px
  `--color-action` border and weight 600 (not colour alone, A7), and a
  `Highlight` border under forced colours (A20). Only `Badge`'s `neutral`
  and `outline` are used.

## Rankings (`FRONTEND-066`)

`/rankings` (`RankingsPage`, lazy, public; ADR 0038, ADR 0040 items 1–2).
A 404 from the board read renders `NotFoundView`.

- **The address holds the state:** `?board=points|beat_model`,
  `?period=YYYY-MM|YYYY-YY`, `?scope=global|following`; a missing or invalid
  value is the default (points, this US Eastern month, global; the season on
  Beat the model), and every change replaces the history entry.
- **Controls:** `SegmentedTabs` "Board" (Points, Beat the model); on Points a
  "Period" select (this month, earlier months of the season newest first,
  the season), on Beat the model the season as text; `SegmentedTabs` "Scope"
  (Global, Following). `periods.ts` carries its own Eastern day and 1 August
  season rule.
- **The read:** `GET /predictions/leaderboards` (`board`, `period`, `key`,
  `scope`), paged by `before_rank` from the answer's `next_before_rank`
  ("Load more" appends); a guest never reads Following and sees "Sign in to
  see your friends".
- **The table:** a captioned `ScrollTable` ("Points · November 2026 ·
  Global"): Rank, Player (row header, a link to the profile), Points or Net
  (`won − lost`, U+2212), W–L, Accuracy. A shared rank reads "T-2" with the
  hidden "Tied for 2nd" (`rank.ts`). The minimum line comes from the
  answer's `minimum`; Following has none.
- **The viewer:** the `me` row is pinned in a first `tbody` with a hidden
  "(you)"; unranked, it shows "N more picks to qualify" or, when
  `needs_verified_email`, the verify link to `/settings` (global only). The
  viewer's row among the entries has `aria-current` and the shared
  current-row look (tint, inset rule, bold).
- **The ghost row** (Points only, when `model_row` is set): "Our
  prediction", "if it picked every game", unranked, placed before the first
  entry with fewer points, dashed and muted. Only among entries.
- **An empty Points board** (`FRONTEND-076`, UI review F21; no entries,
  every page loaded): the scope's empty state, then one muted `<p>` from
  `modelLine.ts`'s `modelLineText`, "Our prediction, if it picked every
  game: 12 points, 8–4." (none when `model_row` is null). No ghost row; a
  table only for the viewer's pinned `me` row, above the empty state.

## Picks on the profile (`FRONTEND-067`)

- **The record line** (`PicksRecord`, every profile): `GET
  /predictions/users/{id}/record` for the current season (`periods.ts`), one
  `<p>`: hidden "Picks this season:", then "38–21 · 412 pts · vs our
  prediction 9–6" (en-US points; the vs part only when that record isn't
  0–0). Nothing at 0–0, while pending, on a 404 or on a failure.
- **Your picks** (`YourPicks`, own profile only, `section#picks`): it waits
  for `usePredictionsAvailable()`, so with predictions off the profile never
  shows even a loading line. `SegmentedTabs` "Picks" (Open, Settled) over `GET
  /predictions/me/picks`, paged by `before_id`. Each row: "BOS at MIA" with
  team icons, the Eastern date, "Your pick: Boston Celtics", "+14" and its
  state; "Game unavailable" when both teams are gone. Arriving at
  `/profile/<own id>#picks` focuses the heading once.
- **One owner for the state words:** `lib/pickState.ts` (`lockText`,
  `pickStateText`, `settledText`) writes "Locks 7:30 PM ET", "Locked", "Won
  +14", "Lost" and "Postponed, not counted" for the pick control, this list
  and FRONTEND-068's cards. On the list, with no game state, the clock
  decides open versus locked; the pick control passes the server's state.
- The importer rule lets `features/profile` import exactly `PicksRecord` and
  `YourPicks`.

## The rail card and Share (`FRONTEND-068`)

- **"Your picks this week"** (`PicksThisWeek`, lazy in the home rail after the search box, for an active account with predictions available): the open picks among this week's games (`GET /predictions/games` from today to the coming Sunday, `periods.ts`), the month rank from the global points board ("12th this month", "Tied for 12th…", or the qualify or verify line), then "Rankings" and "All your picks" (`#picks`). Nothing on a 404; `Skeleton` lines while loading; an alert with Retry on failure.
- **Share** on each non-void row of "Your picks" (`postLinks.ts`): "Share your pick for BOS at MIA" to `/compose?link=pick&ref=<id>&game=<nba_game_id>` ([[0x08c-frontend-compose]]). The one game read both features use is `api/predictions.ts`'s `fetchPredictionGame`.

## The record page (`FRONTEND-063`)

`/predictions/model` (`ModelRecordPage`, lazy, public, not in the
navigation; ADR 0039 items 3–5, [[0x09c-predictions-backtest-results]] "Sources and wording"). One read,
`modelRecordQuery`.
- **404 is not found:** a `null` record renders `NotFoundView`, the
  catch-all's view, so with the flag off the address looks as before.
  Pending: `StatusLine` "Loading the record…"; another failure: an
  `InlineAlert` and Retry.
- **h1** "How accurate is our prediction?", then the model's `name` and
  its `description` (when that is empty, "Our model rates teams from past
  results only (no player or injury data)." instead: F22, said once); when
  `mov_formula_verified` is false, the unconfirmed-formula sentence (ADR
  0049 item 5).
- **Two sections, never merged, each led by one plain figure:** "Tested on
  past seasons" ("The favourite won 66 % of 27,061 past games.", then the
  seasons tested and "This is a backtest, not a live record.") and "Since
  launch" ("The favourite won 7 of 9 games since launch (<since>)
  (<accuracy>)."). The Brier line, beside a coin flip's 0.250, sits in a
  closed native `<details>` "Details"; then the calibration as a captioned
  three-column table ("Our prediction", "Games", "The team won") in a
  `ScrollTable` region, one row per bin, an en dash for a 0-game bin. While
  `live.small_sample`, Since launch shows only its sentence and "Fewer than
  100 games so far…". No chart. An empty section shows one line.
- **Every figure is a field or a direct derivation:** seasons are last
  start year − first + 1; shares are `wholePercent`; `live.won` is whole or
  to one decimal; counts en-US; Brier to 3 places; `since` long-form in
  America/New_York. A static test keeps the fixtures' figures out of the
  shipped files.
- **Bundle:** the page's chunk and CSS are new, and `api.ts` and
  `figures.ts` move into a shared chunk named `figures` (a module named
  `format` would collide with `lib/format.ts`'s chunk).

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
  imports no other feature and does its HTTP through `apiClient` only, and
  that only `features/schedule` (`schedule.tsx`) and `features/games`
  (`GameForecast`) import it.
