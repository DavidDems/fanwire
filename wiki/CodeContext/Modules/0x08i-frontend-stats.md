---
type: reference
---

# 0x08i — Frontend: stats and player pages

**Agent-facing.** Part of [[0x08-frontend]] (index, cross-cutting contracts).

## Stats and player pages (`FRONTEND-009`)

`src/features/stats/` at `/stats/seasons`, `/stats/records` and
`/stats/players`, and
`src/features/players/` at `/players/:playerId` and
`/players/:playerId/stats`. **Public**: sports data is a
read path ([[0x02c-events-routes]] "Players", "Seasons"). Every type is an alias of
the generated schema. The players feature has its own `api.ts`; the
stats reads are `src/api/stats.ts` (below, "The stats navigator").

- **Tabs are routes, not state.** `/stats` redirects to `/stats/seasons`;
  the three tabs (Seasons, Records, Players) are lazy child routes of
  `StatsPage` (one h1 "Stats", then
  `<Tabs label="Stats">`, then the `Outlet`), so the address alone decides
  the tab and Back moves between them. **`components/ui/Tabs` is links that
  look like tabs**: a `<nav aria-label>` of `NavLink`s with
  `aria-current="page"`, deliberately not an ARIA `tablist`, which promises
  arrow-key switching between panels of one page. Its doc comment says so;
  don't "fix" it to `role="tab"`.
- **The nav's Stats item** (lucide `chart-column`) follows Home and is
  current on `/stats/*` and `/players/*`. `NavLink` can only mark its own
  address, so `NavItem` takes `alsoCurrentOn` patterns and renders a plain
  `Link` with `aria-current="page"` on them.
- **Game and player links open the detail modal flow** (`FRONTEND-041`):
  `ROUTE_LINKS`' `gameLink`/`playerLink` and the leaders' links render
  `DetailLink`, a `Link` carrying `useDetailLinkState()`, so the Stats page
  stays mounted underneath; hrefs are unchanged. Team links stay in-page.
- **URL state.** `?season=`, `?team=` and `?q=` live in the address through
  `useSearchParams`. The season defaults to the newest from
  `GET /events/seasons` **without being written to the URL** until the user
  picks one, so `/stats/seasons` stays the address of "the current season".
- **The season view** (rebuilt by `FRONTEND-018`, below): the champion and
  series result in a "Champion" section, or, when the API's `champion` is
  null, one muted `<p>` "Season in progress" with no heading or empty-state
  art (`FRONTEND-070`, UI review F4); one standings table per conference,
  sorted across divisions by the API's rule (win fraction, wins, name) with
  the API's `tie_break` note. Since `FRONTEND-080` there is no toggle and no
  GB, Home, Away or Division: a table reads Team, W, L, PCT, Elo from 40rem
  and Team, W–L ("64–18"), Elo below it. Both cell sets are in the markup;
  `StatsNav.module.css`'s `.wideOnly` / `.narrowOnly` hide one with
  `display: none`. Elo is the team's rating from `api/ratings.ts`, or "–"
  for a team missing from the list. The column is absent unless the read
  answered with at least one team (`stats-nav/ratings.ts` `hasRatings`,
  `FRONTEND-082`): predictions off, a failed read and a season with no
  ratings (before 2003-04, `elo-mov-1` replays from there) all hide it. The
  table never waits for it. Each row is a `StatRow`:
  the team's `LevelLink` is the row's one control, stretched over it, with
  the chevron last (`FRONTEND-070`, F2 and F3). The leaders are in Records > Seasonal
  (`FRONTEND-019`, [[0x08j-frontend-records]]).
- **The team search is a client-side combobox** (`TeamSearch`) over
  `GET /events/teams`, matching name or abbreviation case-insensitively: ARIA
  1.2 `role="combobox"` with a `listbox` and `aria-activedescendant`;
  ArrowDown/ArrowUp, Enter, Escape and click (options take `mousedown`
  with `preventDefault`, so the input keeps focus). Choosing a team sets
  `?team=`, which opens the navigator's team level (record, home and away,
  Elo, the chart and the games); clearing the box returns
  to the season level. Every team in a table links to
  `/stats/seasons?team=<id>`, every game to `/games/<id>`.
- **The player search hits the API**, debounced 250 ms, trimmed, and sends
  nothing for an empty box; the trimmed text goes into `?q=` with `replace`.
  An empty result names the search. Search links here by address
  (`/stats/players?q=<q>`, `FRONTEND-079`): the box arrives filled and the
  results show, from the cache entry Search's Players section already made.
- **Paging without `next_offset`.** `GET /events/games` and
  `/events/players` answer bare lists, so each fetcher sends its page size
  (50, 20) and a page that comes back full is the only sign another may
  follow: Load more shows only then.
- **The player page** (`FRONTEND-073`, the human's item 7), in this order
  and nothing else: the name as the h1 and the attributes as a `dl` (null
  ones left out, height as `6'9"`); the season card; the next-game card; the
  Stats table; the recent games. The season card, the next-game card and
  the recent games show only for an active player, whose newest
  regular-season line is `seasonKey(easternToday())` (`lib/season.ts`).
  - **Season card**, "<season> Regular Season Stats": PTS, REB, AST and FG%
    from the player read's line, each large with a muted ordinal under it
    from `GET .../seasons/{season}/ranks`; no ordinal while it loads, on a
    failure or for a null rank.
  - **Next-game card**, "Next Game": the first `scheduled` game of
    `GET /events/seasons/{season}/schedule?team_id=&date_from=<today>` for
    the team of the games read's newest row: label, away team, the date
    and time in the viewer's zone ("Time TBD"), home team. Absent with no
    game or on a failure.
  - **Stats table**: the heading row ends with "See all", a standalone
    link with the chevron to `/players/<id>/stats` (an ordinary link in the
    modal flow too). STATS, GP, MIN, FG%, 3P%, FT%, REB, AST, BLK, STL, PF,
    TO, PTS; rows "Regular Season" (active only) and "Career", per game,
    percentages to one place. Below 40rem only STATS, GP, REB, AST and PTS
    show (`.wide` cells are `display: none`). No regular games: "No
    regular-season games". Signed in, the Career row holds the one Post cell
    (scope `regular`).
  - **Recent games**: the six newest played games of the games read's first
    page (50, did-not-plays skipped) as team-level result cards, one column
    then two from 40rem: "vs"/"@" and the opponent, the date, a W/L chip, no
    score, "33 PTS · 10 REB · 3 AST"; each card one link to the game with
    `useInFlowLinkState()`.
  - Four reads, no waterfall beyond the schedule's need for the team: player
    and games together, ranks on the season, schedule on the games' team.
    The career and seasons tables, the game log, its chart and Load more
    are gone; playoffs live on FRONTEND-081's "See all". A 404 or a
    non-numeric id is "Player not found"; any other failure is
    `InlineAlert`.
- **The player's stats page** (`FRONTEND-081`, the human's item 7, "See
  all"), lazy `PlayerStatsPage` at `/players/:playerId/stats`: the player
  read only, through `api.ts`'s `playerQuery` (the player page's key and a
  30 s `staleTime` on the option, so See all asks nothing again).
  `PlayerShared.tsx` holds what the two pages share (the id parse,
  `PlayerGate`'s not-found, error and loading states, `fullName`,
  `formatPercent`), so neither chunk pulls in the other. A link back to the
  player (chevron), the h1 "<name>: Stats", then h2 sections "Regular Season
  Averages" and "Regular Season Totals", and "Playoff Averages" and "Playoff
  Totals" only when a playoff line exists (else no playoff word at all).
  Each table, captioned as its h2, is a `ScrollTable` with every column at
  every width; season lines oldest first, SEASON the row header, TEAM each
  team's `TeamIcon` and abbreviation in the order played, and a bold Career
  row (`career_regular` / `career_playoffs`, TEAM empty) in the `tfoot`.
  Averages: SEASON, TEAM, GP, GS, MIN, FG, FG%, 3PT, 3P%, FT, FT%, OR, DR,
  REB, AST, BLK, STL, PF, TO, PTS, +/-; made–attempted per game from totals over
  games ("8.5–19.8"), the API's per-game figure where it sends one, else the
  total over games, to one place. `+/-` (`EVENTS-028`) is the plus-minus total over `plus_minus_games`, one place and signed (`+3.4`, `−1.2`, `0.0`), "–" when none was recorded; a fact column, never sorted or ranked, and only in the averages. Totals: the same without GP, GS, MIN and +/-,
  whole numbers ("397–835"). Percentages to one place, null "–". Styles:
  `PlayerStatsPage.module.css`.
- **The team level** (`FRONTEND-037`) charts the cumulative record over played games in date order: per
  game, a wins bar above a baseline and a losses bar below it, "Wins" and
  "Losses" labelled, month-only axis labels, and no overall record. Since
  `FRONTEND-070` (F5) the labels never scale: neither `svg` has a `viewBox`,
  the plot is `12.5rem` tall at every width with bars and month labels placed
  across in percent of its width, "Wins" and "Losses" sit in a fixed `4rem` column beside it, and
  a month is named only 15 % or more of the plot's width after the last
  name. Its accessible name gives the team and season; `FRONTEND-080`
  removed the "Record after each game" table, as the cards list every
  result. The record list ends with an Elo pair, present only when the
  season's ratings include this team. A team level's name, breadcrumb and
  icon are the team season's own (the era name, `FRONTEND-082`); the cached
  teams list, today's names, stands in until that read answers. The games follow under an `h3` "Games" that labels their list
  (none when there are no games), as result cards in API order
  (newest first): one link each to `/games/<id>?season=<level season>`, the
  selected team first ("Celtics vs Knicks" / "at"), short names, a W/L chip
  (solid W, outlined L, the word in hidden text), then the date
  (`EEE d MMM`, "Tue 3 Dec"), the score, and the label, or the type when it
  is not "regular" ("Regular season" is never shown). Since `FRONTEND-070`
  (F6) the list holds the five most recent played games (the first five
  not 0–0) when there are more than five games, with an `ExpandToggle`
  "Show all N games" / "Show fewer games" under it (N counts every game)
  that shows the whole list in place; five or fewer games are all shown,
  with no control. One column, two from 36em of container width, row-major. An unplayed
  0-0 game has no chip, reads "Not played yet" and counts in no total. While a
  new team-season read is pending, the previous result stays visible with an
  updating status.
- **Every table** has a `caption` and `th` with `scope`, and sits in its own
  `ScrollTable` region (`role="region"` named by the caption, `tabIndex=0`,
  `overflow-x: auto`): at 360 px the tables scroll and the page does not
  (checked in Chromium, 2026-10-16). Since `FRONTEND-052` every table is the
  one shared `components/ui/ScrollTable` (with `ColumnHeader`), which owns the
  markup and roles only and imports no stylesheet: each caller passes its own
  classes. The stats navigator, the compose picker and the leaders pass the
  navigator's `StatsNav.module.css` (`scroll`, `table`, `name`); the player
  page passes `Players.module.css` (`scroll`, `table`, `caption`, `name`),
  its stats page `PlayerStatsPage.module.css`.
  `features/stats/Stats.module.css` holds no table rules since `FRONTEND-019`
  (R24).
- **Teams are read in one place**, `src/api/stats.ts` (`fetchTeams`,
  `TEAMS_KEY`, `["events", "teams"]`), used by `SeasonsTab`, `ProfileSettings`
  and `ProfileSetupPage` (`FRONTEND-052` retired the profile and setup copies).

### "Post about this" (`FRONTEND-017`)

- **Signed-in only** (the human, 2026-10-22), from `useAuth()`: a guest would
  go through `RequireAuth`'s sign-in and could lose the attachment on the way.
  A guest's page and tables are exactly what they were.
- **Offered only where `POST /posts` would accept it**, by FRONTEND-013's
  picker rules: the game page's result link for a completed game (not 0–0),
  one per played box-score row (`seconds_played` not null), and the player
  page's Career row when it has regular-season games.
- **Links, to FRONTEND-013's address** ([[0x08c-frontend-compose#sports-data-attachments-frontend-013]]), built in one helper
  per feature, `features/games/postLinks.ts` and
  `features/players/postLinks.ts`. Not a shared one in `features/stats/`: the
  isolation tests keep both folders from importing it. Each is the only file
  in its folder that names `/compose`, which `postLinks.test.ts` pins. The
  links carry no flow state, so from the modal they simply leave it.
- **Placement.** The result link sits under the score heading. In the box
  score and the Stats table it is a trailing column, only for a signed-in
  viewer (a visually hidden "Post" header), so the row header keeps its one
  link and the stat columns stay put; the column scrolls with the table at
  360 px. The visible text is "Post" with `SquarePenIcon`; the accessible
  name says what about ("Post about Scottie Barnes’s game", "… LeBron James’s
  regular-season career"). The space after "Post" is visible text, outside
  `VisuallyHidden`, whose text starts at "about" (`FRONTEND-045`): jsdom 31
  drops a hidden span's leading space and names the link "Postabout …", and
  `expectSpaceOutsideHiddenText` in `src/test/post-about.ts` pins it.

### The stats navigator (`FRONTEND-018`)

Brief 20, stage 2. One navigator for the Stats page and the compose stats
picker (`FRONTEND-021`).

- **Its home is `src/components/stats-nav/`**, outside `features/`, so
  compose may use it. `StatsNavigator` renders a **stack of levels**:
  - a breadcrumb, `nav` "Stats path", whose items return to their level,
    with the last one `aria-current="location"`. `rootCrumb={false}` hides
    it while the stack is one level deep, where it only repeats the `h2`
    (the records home and the Seasons tab's season level, 2026-11-04);
  - Back, shown only when the stack is deeper than one;
  - the top level's `h2` (`tabIndex -1`) and view.
- **The levels are data** (`types.ts`): `{ kind: "season", season, conf }`
  and `{ kind: "team", season, teamId }`. The union is meant to grow (the
  picker adds a game and a box-score level). `SeasonLevel` shows the
  champion and the standings under a `SegmentedTabs` "Conference" bar (All,
  East, West), filtered on the client from the one standings read.
  All is one table captioned "All teams", every team ranked together by win
  percentage, wins, then name; East and West are one table each, ranked within
  the conference. Every standings table leads with a `#` rank column.
  `TeamLevel` shows the record, the splits and the games. `PlayerResults` is
  the Players search's result list: each result one `StatListRow`
  (`FRONTEND-073`, F2) whose control is the adapter's `playerLink` (the
  name), stretched over the row, with "position · team · seasons" muted
  outside it.
- **Router-agnostic, by test.** No file in `stats-nav/` imports
  `react-router-dom` or anything under `features/`.
  - The caller owns the stack, through `open`, `replace` (the conference
    tab) and `pop(toDepth)`.
  - An adapter says how a game or a player is linked. With `levelHref`, the
    level controls are real links whose plain click calls the callback.
  - `StatsNavigator.test.tsx` drives it from React state with no router,
    as the picker will.
- **`SeasonsTab` is the route adapter.**
  - `?season=` and `?conf=east|west` give the season level; All is not
    written, and an unknown value is All.
  - `?team=` gives the team level.
  - `open` and `pop` push the new address, and a conference tab replaces it.
- **Focus** moves to the new level's heading only when a navigator control
  moved the stack. A cold load, the browser's Back or a tab moves none.
- **The reads are `src/api/stats.ts`.** It holds the old `features/stats/api.ts`
  with the same keys, one `ok()` check per fetcher, and `queryOptions`
  factories (`championQuery`, `standingsQuery`, `leaderBoardsQuery`,
  `teamSeasonQuery`) with `staleTime` `SEASON_STALE_TIME` (5 minutes).
  - Requests per screen, pinned in `stats-requests.test.tsx`: a cold
    `/stats/seasons` makes 5 (with the season's ratings read, sent even
    with predictions off, a 404); switching tabs makes 0; opening a team
    makes 1; Back makes 0.
- **Lazy.** Nothing in `stats-nav/`, `api/stats.ts` or `api/ratings.ts` is reachable from the
  entry (`stats-nav-lazy.test.ts`). Since two tabs import it, Rollup puts
  the navigator in a shared `StatsNavigator` chunk (`FRONTEND-019`).
- **No layout shift on load.** The champion's place holds one line while it
  loads ("Loading the champion…", no heading); a finished season's
  "Champion" section then grows by its heading once, and a season in
  progress, the default view, never moves. The All standings' place is held at the one table's
  height by a static `Skeleton` while they load.
- **The leaders are not on Seasons**: they are Records > Seasonal
  (`FRONTEND-019`, [[0x08j-frontend-records]]).
