# FRONTEND-079: players on Search (F26)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md` F26, approved ("I will validate this choice
further once I see an implementation"). This is the track's last unit. Mode
`hand`. Load `ui-dev` (`.claude/skills/ui-dev/SKILL.md`) with `frontend-unit`.

## Why

The site-wide search is where a fan types a player's name. `/search?q=curry`
says "No accounts match" and "No posts match", while Stats › Players finds
Stephen Curry and four others for the same word.

## Design, settled from the code

- **No new API.** `GET /events/players?q=` is what `PlayerResults` calls
  (`api/stats.ts:154-164`, page size 20). Reusing `playerSearchKey(q)` means
  a fan who goes on to "All players matching" lands on a page whose first
  page is already cached.
- **`PlayersTab` already takes `?q=`.** It reads the address into its box and
  searches what the address says (`PlayersTab.tsx:23-36`). So the link is
  just `/stats/players?q=<q>`, and `features/stats` is a forbidden path for
  this unit.
- **One row component.** Search's player rows and Stats › Players rows show
  the same player the same way. Export `PlayerResults`' row from
  `components/stats-nav/` (shared UI, which `features/search` may import)
  instead of writing a second one. Search may not import
  `features/stats` (`search-isolation.test.ts`, "imports no feature but
  feed").
- **`ResultSection` gains "Players"** in its title union, so the pending,
  failed and empty states match Accounts and Posts.
- **The search scope test still holds.** `search-scope.test.ts` pins that the
  games filter and its client code are gone. Players come from `api/stats`,
  not from a search route, so nothing it scans comes back. Update
  `SearchPage`'s doc comment ("Accounts and posts only"), since it would
  become false.

## Defaults chosen by the Director

- **A default `*/events/players` handler** returning `[]` in `test/server.ts`,
  as FRONTEND-061 did for predictions. Otherwise every existing `/search`
  test would meet an unhandled request (`setupTests.ts`, `onUnhandledFrame:
  "error"`). The cost: a test that relied on an unexpected players request
  failing loudly no longer does. Its own `playersStub` still records and
  overrides.
- **The player row links to the full page** (`/players/<id>`), not the detail
  modal. Search isn't in the Stats modal flow.
- **"All players matching" shows whenever one player matches,** even with
  three or fewer, because it is also the way to the fuller Stats view.
- The Players section is on `/search` only. The home rail's search preview
  (`SearchRail`, accounts and posts) is unchanged; adding it there is a
  candidate for the next review.

## Tests

`features/search/search-players.test.tsx`, with fixtures in `test/search.ts`
or `test/stats.ts` (five Curry-matching players).

## Traps

- **The query key is a contract.** Use `playerSearchKey(q)` exactly. A test
  checks that one request serves both pages.
- **Quotes.** The app writes queries in typographic quotes (“…” in
  `RecordsLevel`'s empty state). Use the curly single pair the finding
  quotes, ‘curry’, and check that `typographic-apostrophes.test.ts` (compose)
  isn't affected.
- **`q` trimming.** `SearchPage` trims `q`, and the link passes the trimmed
  value.

## Browser pass

`/search?q=curry` at 1280 and 360 (Search was NOT DONE at 360 in the review),
then the link through to Stats › Players. Then keyboard, axe, and the
signed-in Accounts and Posts sections unchanged.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/layout.md` §3: the `/search` row (Players, Accounts, Posts).
- `FrontendUI/components-map-pages.md`: the `SearchPage` row.
- When the track ends: the FrontendUI map updates the units listed, and
  `TODO/03-ui-review.md` is marked done (F23 stays open).
