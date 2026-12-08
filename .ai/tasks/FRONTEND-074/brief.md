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
- **One toggle for both teams.** The two box scores sit under the game page's
  team tabs (`game-tabs.test.tsx`). A fan who opens the full view on one team
  expects it on the other, so the state lives in `GamePage` and is passed
  down.
- **The full view reorders only PTS.** The finding says "PTS moved to right
  after MIN". Every other column keeps today's order, and the Totals row
  follows the same order.
- **The scroll hint goes in both views,** as the finding says: "the toggle
  replaces it". The full view still scrolls inside its focusable region with
  the existing arrow-key handler (`scrollWithKeyboard`).
- **F19 removes one element.** The group is named by the hidden sentence
  (`predictionSentence`), which already starts "Our prediction:". Removing the
  visible label changes no accessible name.

## Defaults chosen by the Director

- The muted line is position · minutes ("F · 27:04"), and minutes alone for a
  bench player, who has no starting position.
- The expanded label is "Short box score". The finding names only "Full box
  score", and the label must say what pressing does (ui-dev: "the control's
  label says what it does").
- The toggle sits above the team tabs' panel, once.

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
