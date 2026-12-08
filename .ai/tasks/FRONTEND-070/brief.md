# FRONTEND-070: Stats › Seasons, and the shared row and expand control (F2, F3, F4, F5, F6)

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

From `TODO/03-ui-review.md`, all approved ("I will validate this choice
further once I see an implementation"). On F2 the human added: "might ask you
to make the stats without links still look the same as the ones with links
just for the sake of uniformity". So build the row so that a later unit can
put a non-link row in the same look without another component. Mode `hand`.
Load `ui-dev` (`.claude/skills/ui-dev/SKILL.md`, and
`.claude/skills/ui-dev/references/stats-patterns.md` sections 2, 3 and 5) with `frontend-unit`.

## Why

- **F3 (P1):** at 360 the standings scroll sideways, and GB, the figure that
  answers "where does my team stand", is cut off. Rows are 41 px, and only
  the name is a link.
- **F4:** "No champion yet" spends about 200 px of the first screen.
- **F5:** the record chart's 14 px labels measure about 8 to 10 px at 360.
- **F6:** 24 undated cards with no "more".

## Design, settled from the code

- **The row is a table row.** Standings, a record level (071), the leader
  dialog (072), the game log (073) and the box score (074) are comparisons
  that keep `<table>`, `caption` and `th scope` (`.claude/skills/ui-dev/references/stats-patterns.md` §5).
  - Their row link is the stretched pattern `StatsNav.module.css` already uses
    for record cards (`.cardStretched`): the row header's control gets an
    `::after` over the `tr`.
  - It works with every control the adapters return (`LevelLink` as a link
    or a button, `DetailLink`, `Link`), so no adapter changes.
  - The list form (a whole `<li>` wrapped in the link) is added by the first
    unit that lists rows, FRONTEND-073, in the same `StatRow` files (YAGNI).
- **One expand control, not two.** "More stats" and "Show all N" are the same
  widget: a button with `aria-expanded` that flips local state. One
  `ExpandToggle` with caller labels covers both. The F12 and F17 units pass
  their own words.
- **F4 reads "in progress" from `champion: null`.** That is the one signal the
  page has. The API's other champion fields are null too in that case.
- **F5 without measuring.** The label column (`ResizeObserver`) is off-limits
  (`ui-css.test.ts` bans runtime styling work in the primitives, and jsdom
  has none). So:
  - the labels' `svg` gets no `viewBox`, which makes its units CSS pixels;
  - bars and labels take `x` in percentages;
  - the "Wins" and "Losses" labels sit in a fixed column beside the plot;
  - a fixed `rem` height keeps the chart's height at every width, as the
    finding asks.
  The month labels stay `<text>` inside the `img`, so
  `SeasonsTab.test.tsx`'s chart test (`:384-403`, `querySelectorAll("text")`)
  still reads them.
- **F6's "five most recent"** counts played games only. In-progress seasons
  hold scheduled 0–0 games, and newest-first puts them on top
  (`unplayed-games.test.tsx`), so a plain first-five could show five future
  games. "Show all" shows the API's list as today, unplayed included.

## Defaults chosen by the Director

- One "More stats" toggle for both conference tables, above them inside the
  Standings section. It stays open across All / East / West.
- Expanded standings are today's eight columns exactly, plus the row link.
- Loading the champion shows a one-line hold with no heading. A finished
  season then grows by its heading once; the current season, the default
  view, never moves.
- The date is local `EEE d MMM` from the API's naive date-time, as the chart
  already parses it (`parseISO`).
- Non-regular games keep their label after the score ("Tue 3 Dec · 98–107 ·
  Emirates NBA Cup").
- "Show fewer games" collapses back. Focus stays on the button.
- The compose picker gets the same team level, because it draws the same
  component.

## Tests

New files:

- `components/ui/stat-row-css.test.ts` (static);
- `components/ui/ExpandToggle.test.tsx`;
- `features/stats/standings-rows.test.tsx`;
- `features/stats/season-in-progress.test.tsx`;
- `features/stats/team-chart-labels.test.tsx`;
- `features/stats/team-recent-games.test.tsx`.

Fixture additions go in `test/stats.ts`, for example a 24-game team season
with a Cup game and unplayed games. The existing tests that pin the old
design are listed in the spec. Change only those lines, in the test commit.

## Traps

- **`base.css` loads after module CSS.** FRONTEND-069 put the link rules in
  `:where()`, so a single class wins. Don't add a bare `a` rule anywhere.
- **Dark `--color-link` must never sit on `--color-surface-muted`**
  (`accessibility.md`). The row's control is `--color-text` in every state.
- **A positioned `tr`** is the least reliable part of the stretched pattern.
  Check Safari and Firefox at review (`.claude/skills/ui-dev/references/stats-patterns.md` §3).
- **The picker.** `StatsPicker` mounts the same `StatsNavigator` without
  `levelHref`, so `LevelLink` is a button there. The `::after` selector must
  cover `button` too, and `AttachmentPicker.test.tsx` must pass unchanged.
- **Unhandled requests fail tests.** The toggles make no request; assert the
  standings and team-season reads stay at one each.

## Browser pass

The ui-dev loop:

- before and after `measure.js` on `/stats/seasons` and a team level, at 1280
  and 360, light;
- no sideways scroll at 360;
- `smallText` empty for the chart;
- keyboard through the rows and the toggles;
- 200 % zoom, forced colours and axe.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/components-shared.md` §2: rows for `StatRow` and `ExpandToggle`.
- `FrontendUI/components-map-pages.md`: the `SeasonLevel` and `TeamLevel`
  rows (standings, champion line, chart, recent games).
