# FRONTEND-073: the player page as the human specified it, and Stats › Players results (F2)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md`, all approved ("I will validate this choice
further once I see an implementation"). F2's results part comes from the
finding's own list ("Stats › Players results (to the player)"). Mode `hand`.
Load `ui-dev` (`.claude/skills/ui-dev/SKILL.md`) with `frontend-unit`.

## The human's words (2026-12-09, item 7)

After testing the earlier sections, the human rewrote this page: "modify and
remove everything that isn't the following in its exact order".

1. The player's facts, as today.
2. If the player is on a roster now, this season's stats in a card. The
   human's picture shows PTS, REB, AST and FG%, each with its league rank.
3. If the player is on a roster now, the next game in a card: the game's
   label, the two teams and the date and time.
4. The Stats table, with the column order of the human's picture: GP, MIN,
   FG%, 3P%, FT%, REB, AST, BLK, STL, PF, TO, PTS. It has a Regular Season
   row and a Career row.
5. If the player is on a roster now, recent games as a two-column grid (one
   on a phone), shaped like a team level's game cards. Each card shows W or
   L with no score, then PTS, REB and AST in its bottom left, and the card
   is a link.

The human answered two questions: ranks are among qualified players, and
playoffs live only on the "See all" page (FRONTEND-081).

This replaces F15, F16 and F17's designs. The chart, the strip and the game
log are gone, so their fixes go too. F2's results part is unchanged.

## Design, settled from the code

- **"On a roster now"** means the newest regular-season line is today's
  season. The app keeps no rosters, and this matches what a fan sees on the
  team level. Today's season needs `seasonKey` and `easternToday`, which live
  in `features/predictions/periods.ts`, and `features/players` may not import
  that file. They move to `lib/season.ts`, the move the old brief deferred.
- **Ranks need the server.** Ranking takes every qualified player's line,
  and the page has only this player's. The ranks read ranks one season's
  `player_season_totals` with a window function. It applies the leader
  boards' qualification rule (`service.py`, the games rule near `:1329`),
  so a rank agrees with Stats › Leaders. That's two statements on about 500
  rows.
- **The next game needs no new route.** The schedule read already filters by
  `team_id` and `date_from`. The team is the `team` of the newest game in
  the player's games read, which the page loads anyway for the cards.
- **The cards reuse the team level's card shape** (FRONTEND-070), from the
  player's side: the score is replaced by the player's line.
- **The list form of `StatRow`** (F2) is as the old brief said: a list row
  keeps the name as the link and the muted line outside it.

## Defaults chosen by the Director

- Six recent games, which fill a two-column grid evenly. The human's picture
  shows five rows.
- No broadcaster on the next-game card, because the app has no such data.
- The Stats table drops to GP, PTS, REB and AST below `40rem`, the rule the
  human chose for Seasons and the box score. "See all" keeps every column.
- The signed-in "Post about this" keeps its place on the Career row.

## Tests

New files:

- `backend/tests/events/test_player_ranks.py`;
- `features/players/player-page-order.test.tsx`;
- `features/players/player-page-css.test.ts`;
- `lib/season.test.ts`;
- `components/stats-nav/player-result-rows.test.tsx`;
- additions to `components/ui/stat-row-css.test.ts` for the list form.

`PlayerPage.test.tsx` loses the old sections' tests. Its request and DNP
assertions stay where they still apply. The test author lists every other
break first.

## Traps

- **A positioned `li` with a `::after`** must not cover the picker's
  "Choose" semantics. The picker passes a button as `playerLink`, and the
  stretched rule must cover `button` too.
- **The card link's state.** Inside the detail modal, `useInFlowLinkState()`
  makes the game the flow's next detail. Keep that hook on each card.
- **Four reads, no waterfall.** The player and games reads run together. The
  ranks read needs only the season, and the schedule read needs the games
  read's team. Nothing else waits.
- **`periods.ts` is in a lazy chunk shared with the schedule.** Moving its
  helpers must not pull `lib/season.ts` into the entry. Check the budget.

## Browser pass

The ui-dev loop on an active player (the review used `/players/412`), a
retired player and `/stats/players?q=curry`, at 1280 and 360, light and dark.
Then signed in (the Career row's Post cell), keyboard, 200 % zoom, forced
colours and axe.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-map-pages.md`: the `PlayerPage` and
  `PlayerResults` rows.
- `FrontendUI/components-shared.md` §2: `StatRow`'s list form.
