# FRONTEND-080: the human's corrections to Stats › Seasons

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

The human tested FRONTEND-070 to FRONTEND-072 on screen (2026-12-09) and
wrote corrections. Items 1 to 5 are about Stats › Seasons, which FRONTEND-070
built; they override parts of its spec. Mode `hand`. Load `ui-dev`
(`.claude/skills/ui-dev/SKILL.md`) with `frontend-unit`.

## The human's words (items 1 to 5)

1. "the standings now show a new column 'GB', this column should be removed
   and not shown at all on this website".
2. Remove the "More stats" / "Less stats" toggle. Wide screens always show
   the "more" state and narrow screens the "less" state, with no way to
   switch. More: W, L, PCT, Elo. Less: W–L, Elo.
3. Show Elo on the standings and on a team's page: the rating the prediction
   model uses, readable like a chess rating.
4. On a team's page, remove "Record after each game".
5. On a team's page, add a "Games" heading before the game cards.

## Design, settled from the code

- **Elo already reads like a chess rating.** `elo-mov-1`
  (`backend/app/predictions/forecasting/elo.py`) is 538's NBA Elo: 1500 is
  the mean and teams sit roughly between 1200 and 1800. Round it and show it.
- **Where the number lives.** `team_ratings` holds each team's rating before
  and after every replayed game, per model. A season's Elo is the latest
  `rating_after` in that season, so a past season shows where the team
  finished, and the season in progress shows today's rating.
- **Where the frontend read lives.** `components/` may import nothing under
  `features/`, and `features/stats/` may import no other feature. So the
  read is `api/ratings.ts`, a shared read like `api/stats.ts`. It can't
  consult predictions' availability read, so with predictions off it makes
  one request that answers 404, and the column stays absent.
- **Why a predictions route, not a standings field.** The events module may
  not read predictions' tables (`wiki/CodeContext/Modules/0x00-architecture.md`
  Connection rule), so the standings response can't carry Elo. The page reads
  both and joins by team id. The route sits behind the predictions switch, so
  with predictions off the column is simply absent.
- **Width, not a toggle.** Both cell sets are in the markup and CSS hides one
  at `40rem`, the breakpoint `StatsNav.module.css` already uses. A hidden
  cell is `display: none`, so a screen reader hears only the shown columns.
  The tests read the media rules from the CSS file, since jsdom has no
  layout.
- **The compose picker** draws the same levels, so it gets the same columns.
  Its rows stay buttons.

## Defaults chosen by the Director

- The breakpoint is `40rem` (640 px).
- The Elo header is "Elo" with the title "Elo rating". A team with no rating
  that season shows "–".
- On the team level, Elo is the last pair of the record list, after Away.
- "Games" is an `h3`, the same level as the season level's "Standings".
- The removed "Record after each game" table was the chart's data-table
  alternative. The chart's accessible name still gives the final record, and
  the game cards below list every result, so no data is lost to a screen
  reader.

## Traps

- **Bundle budget.** FRONTEND-070's budget file already claims
  `StatsNavigator`, `SeasonsTab` and friends, and `combine()` throws on a
  second claim. So this unit raises the ceilings in
  `bundle-budgets/FRONTEND-070.ts` and has no file of its own.
- **The ratings read must not delay the standings.** Render the table as soon
  as the standings arrive, and fill the Elo cells when the ratings do. Don't
  gate the table on both reads.
- **Lazy.** `api/ratings.ts` must stay out of the entry chunk, like
  `api/stats.ts`. `stats-nav-lazy.test.ts` names it.
- **Two requests per season, not per conference.** All / East / West switch
  views of one read. Assert the count.

## Tests

New files: `backend/tests/predictions/test_reads_ratings.py`,
`api/ratings.test.ts`,
`features/stats/seasons-feedback.test.tsx` and
`features/stats/seasons-feedback-css.test.ts`. The existing tests to change
are listed in the spec. The test author lists every other break first.

## Browser pass

The ui-dev loop on `/stats/seasons` and one team level, at 1280 and 360,
light and dark, as a guest against live data. Then keyboard and axe.
