# FRONTEND-074: the game page (F18, F19)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md`, both approved ("I will validate this choice
further once I see an implementation"). Mode `hand`. Load `ui-dev`
(`.claude/skills/ui-dev/SKILL.md`, `.claude/skills/ui-dev/references/stats-patterns.md` §3 "One control a row" and
section 5) with `frontend-unit`.

## Why

- **F18 (P1):** PTS is the 18th column. Its left edge measured 1,334 px
  against the table's right edge of 1,044 px, so it is off-screen at 1280 as
  well as at 360. Rows are 30 px, and only the name is a link.
- **F19:** three lines carry one figure.

## Design, settled from the code

- **The box score stays a table** (`.claude/skills/ui-dev/references/stats-patterns.md` §5) and uses FRONTEND-070's
  table-row `StatRow`. The row header's player link is stretched over the
  row.
- **"Post" is the one sanctioned second control** (`.claude/skills/ui-dev/references/stats-patterns.md` §3 names
  the box score's "Post" as the example). It sits above the stretched area
  with its own target. Signed-in states were NOT DONE in the review, so the
  browser pass checks it.
- **The human's columns (2026-12-09, item 6) replace the toggle.** The
  human tested the earlier sections and wrote: "the order should be; MIN,
  PTS, FG, 3PT (3PM-3PA), FT, REB, AST, TO, STL, BLK, PF, +/-", plus a row at
  the bottom with the team's three shooting percentages. Asked how a phone
  should show 12 figures, they chose the Seasons rule: columns by width, no
  toggle. A phone gets Player, MIN, PTS, REB, AST and +/-.
- **Both widths are one table.** The hidden cells are `display: none`, so a
  screen reader hears only the shown columns. jsdom has no layout, so the CSS
  test reads the media rule from the file.
- **No query cost.** Every figure, `plus_minus` included, is already in
  `GET /events/games/{id}`. The change is rendering only.
- **The scroll hint goes.** The wide table fits at 1280. The region keeps its
  keyboard scroll for widths between 40rem and the table's width.
- **F19 removes one element.** The group is named by the hidden sentence
  (`predictionSentence`), which already starts "Our prediction:". Removing the
  visible label changes no accessible name.

## Defaults chosen by the Director

- The muted line is the starting position only ("F"), because minutes are a
  column now. A bench player has no second line, and every row is the tall
  form so rows stay one height.
- The bottom row's header reads "Percentages". It is wide-only, because its
  three columns are.
- +/- reads "+7", "-3" or "0". The Totals row leaves +/- empty.

## Tests

New files:

- `features/games/box-score-rows.test.tsx`;
- `features/games/box-score-css.test.ts`;
- `features/predictions/forecast-label.test.tsx`.

The old-design lines to rewrite are listed in the spec. `game-forecast.test.tsx`'s
`MAIN_TEXT` is the 404 page's whole text, so it changes with the box score.
Its point (predictions off changes nothing else) stays.

## Traps

- **`?line=` in the modal.** `revealRow` scrolls the dialog's own scroller,
  not the page (`BoxScore.tsx:263-288`). Keep it, and check that a stretched
  `::after` doesn't change the row's measured box.
- **The current row's look** is tint, inset rule and bold, never tint alone
  (A7). It sits on top of the row's hover fill, so check that both read.
- **Dark `--color-link` on a hover fill.** The player link is `--color-text`.
  The Post link sits in a hovered row, so it can't be `--color-link` either:
  use the text colour with its icon.
- **The compose picker** has its own box-score table (`AttachmentPicker.test.tsx:568`).
  This unit doesn't touch it.

## Browser pass

The ui-dev loop on a game with a box score and a forecast (the review used
`/games/29770`, and `?line=749174`), at 1280 and 360. Do it as a guest and
signed in (the Post cells), in the modal and on the page. Then keyboard,
forced colours and axe.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-map-pages.md`: the `BoxScore` and `GameForecast`
  rows.
- `FrontendUI/layout.md`: the game page row, if it names the scroll hint.
