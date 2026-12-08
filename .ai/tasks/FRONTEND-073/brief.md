# FRONTEND-073: the player page and Stats › Players results (F15, F16, F17, F2)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md`, all approved ("I will validate this choice
further once I see an implementation"). F2's results part comes from the
finding's own list ("Stats › Players results (to the player)"). Mode `hand`.
Load `ui-dev` (`.claude/skills/ui-dev/SKILL.md`) with `frontend-unit`.

## Why

- **F15 (P1):** the chart is wrong. Segments cross and run over the "Game
  log" heading.
- **F16 (P1):** 11 to 14 figures a row. "This season against last" means
  reading across a 14-column table.
- **F17:** 50 games × 13 columns (631 figures), the date the only link, and a
  table that repeats the chart.
- **F2:** a 21 px underlined name in a 74 px result row.

## Design, settled from the code

- **F15's cause.** Each segment is a unit `<line>` scaled by its length on x.
  The `stroke-linecap: round` cap is scaled with it, so each cap grows to
  about the segment's own length and runs past both ends. The
  `transform-origin` and `transition: transform` in `Players.module.css`
  belong to the same approach. Replace the whole construction with one path
  through the points (what the team level's chart does without transforms),
  and drop the transform rules.
- **The points helper is pure** (`chartPoints.ts`), so the test pins
  coordinates and order without layout, as the finding asks: "a unit test
  checks that the path's points match the ten games in order".
- **The list form of `StatRow`** is the same stretched-control idea as the
  table form. A list row keeps the name as the link and the muted line
  outside it, so the link's accessible name stays the name.
  `PlayersTab.test.tsx` and the picker tests find results by name.
- **The game log's two-step button** keeps the request the same: 50 a page,
  `players/api.ts` untouched. The first page is already loaded, so showing 10
  first costs nothing. Showing the rest of the first page needs no request.
  Only past it does the button fetch, exactly as "Load more games" does.

## Defaults chosen by the Director

- **The strip's heading names its season** ("2026-27 season") rather than
  saying "This season". The page has no source for today's season: the
  player read doesn't say it, and the helper that computes it lives in
  `features/predictions/periods.ts`, which `features/players` may not import.
  For an active player the two read the same. Open to the human. Moving
  `seasonKey`/`easternToday` to `lib/` would make "This season" exact; that
  is a later unit if the human wants it.
- "last season 13.8" when the previous line is the season just before.
  Otherwise the season is named, so a gap year never reads as "last season".
- Default career and season tables: PTS, REB and AST, with games (and teams
  on a season row) on the muted line, as the finding says. The season table's
  Type column folds into the label ("2024-25 Playoffs").
- **The career "Post" cell stays in the default view.** It's the row's only
  control (career rows lead nowhere). Signed-in states were NOT DONE in the
  review, so check them in the browser pass.
- Game-log rows use the tall form, because every row has the date line.

## Tests

New files:

- `features/players/player-chart.test.tsx`;
- `features/players/player-tables.test.tsx`;
- `features/players/player-game-log.test.tsx`;
- `components/stats-nav/player-result-rows.test.tsx`;
- additions to `components/ui/stat-row-css.test.ts` for the list form.

`PlayerPage.test.tsx`'s old-column and "Load more games" tests change. Keep
their request and DNP assertions.

## Traps

- **A positioned `li` with a `::after`** must not cover the picker's
  "Choose" semantics. The picker passes a button as `playerLink`, and the
  stretched rule must cover `button` too.
- **The game link's state.** Inside the detail modal, `useInFlowLinkState()`
  makes the game the flow's next detail (`GameLogRow`, `:586-589`). Keep that
  hook in the row.
- **No sideways scroll at 360 by default.** If PTS/REB/AST plus the game
  cell don't fit, say so in the PR rather than shrinking type
  (stats-patterns §5).
- **`useInfiniteQuery` pages** are unchanged. Assert the request count in the
  test.

## Browser pass

The ui-dev loop on a player page (the review used `/players/412`) and
`/stats/players?q=curry`, at 1280 and 360, light and dark: the chart in dark
was where the bug was first seen in real Chrome. Then signed in (the Post
cells), keyboard, 200 % zoom, forced colours and axe.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-map-pages.md`: the `PlayerPage` and
  `PlayerResults` rows.
- `FrontendUI/components-shared.md` §2: `StatRow`'s list form.
