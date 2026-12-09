# FRONTEND-081: the player's "See all" stats page

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

The human specified this page on screen (2026-12-09, item 7), with two
pictures: averages and totals by season, each with a Career row. Mode
`hand`. Load `ui-dev` (`.claude/skills/ui-dev/SKILL.md`) with
`frontend-unit`. It follows FRONTEND-073, which rebuilds the player page.

## The human's words

"there needs to be a 'view all' page to accompany the button. Here are two
images showing what the format and content shown on this page should be,
nothing more, nothing less." Asked about playoffs, the human chose to show
them on this page only.

## Design, settled from the code

- **No backend work.** `GET /events/players/{id}` returns every season line
  with its totals and `games_played`, and both career lines. Per-game
  made–attempted figures are totals over games. The player page already
  makes this read, so the new page shares its query key.
- **The column order is the human's pictures.** Note the totals table has no
  GP, GS or MIN.
- **Every column at every width.** This is the "all" page. On a phone the
  tables scroll inside their `ScrollTable` region (it's focusable, has a
  name and arrow-key scroll), and the page itself never scrolls sideways.

## Defaults chosen by the Director

- Oldest season first, as in the human's pictures (the API sends newest
  first).
- The page title is "<name>: Stats", with a back link to the player page.
- A season split across teams lists each team's icon and abbreviation.

## Tests

New file: `features/players/player-stats-page.test.tsx`. The test author
lists every existing test the route or link breaks before writing any.

## Browser pass

The ui-dev loop on a long career with playoffs and on one without, at 1280
and 360, light and dark, then keyboard scroll and axe.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-map-pages.md`: a `PlayerStatsPage` row.
