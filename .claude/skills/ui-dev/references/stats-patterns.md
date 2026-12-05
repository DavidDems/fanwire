# UI dev — stats patterns

How to build what UI-review findings usually ask for. A finding's own wording
wins over this file. Tokens are from `frontend/src/styles/tokens.css`.

## 1. Summary first, more on demand

A surface shows the approved default figures, then gives one way to see the
rest. Choose the lightest of these that fits:

| The rest is… | Use |
|---|---|
| A few more columns of the same rows | A **"More stats" toggle**: a `Button ghost sm` with `aria-expanded` and `aria-controls`, which adds the columns in place. The label flips to "Fewer stats" |
| A long list (more than 5 entries) | **Top three to five plus "View all"**, which opens a `Dialog`, as `Leaders` does, or a level or page, as `RecordsLevel` does |
| Detail about one entry (splits, attempts, a game log) | **The row leads to it**: the entry's page or `DetailModal`, and the row shows none of it |
| Rules text, data windows, method notes | A `<details>` with a plain summary ("How this is counted"), closed by default |

The default view is local state unless the finding asks for it in the
address. Don't fetch again on expand: the data the default view used is
usually enough.

## 2. The stat row

For lists of players, teams, games or records, below about five figures a row.

- **Height:** `min-height: 3rem` (48 px) for one line, `3.5rem` (56 px) with
  a muted second line. Padding `--space-3` block, `--space-4` inline. Never a
  fixed `height` (A10).
- **Left:** optional `TeamIcon sm` or `Avatar sm`, then the name at
  `--font-size-md` `--font-weight-semibold`, with an optional second line at
  `--font-size-sm` `--color-text-muted` (team, season, games played).
- **Right:** the figures, right-aligned, `font-variant-numeric: tabular-nums`.
  The primary figure is `--font-size-lg` semibold, the others `--font-size-sm`
  and muted. Keep units in the header or label, not in every cell.
- **End:** a chevron icon (`aria-hidden`) when the row leads somewhere.
- **Between rows:** a 1 px `--color-border` divider, not cards inside cards.

## 3. A row that is one hit area

- **A list entry:** the `<a>` (or `Link`) wraps the whole entry content, with
  `display: flex`.
- **A table row:** a `<tr>` can't be wrapped. Use the stretched link already in
  `StatsNav.module.css` (`.cardStretched`): the row header's link gets an
  `::after` with `position: absolute; inset: 0`, and the row is
  `position: relative`. Check it in Safari and Firefox, because a positioned
  `tr` is the least reliable part.
- **One control a row.** If a row truly needs a second action (the box
  score's "Post"), it sits above the stretched area (`position: relative;
  z-index: 1`) with its own 24 px target, and the finding says so. Otherwise
  move the action to the detail view.
- **States:** `:hover` and `:focus-within` fill `--color-surface-muted`. Focus
  shows the standard ring on the link (A3), drawn with `outline`, so forced
  colours keep it (A20). The current row keeps the shared current-row look:
  tint, inset rule and bold, never tint alone (A7).

## 4. Links without underlines

- **Standalone** (rows, cards, list entries, headings, nav, "View all"):
  `text-decoration: none`. The cue is the shape, the hover fill, the chevron or
  the button look.
- **Inside prose** (a post body, a help or rule line): keep the underline.
  The only other compliant route is 3:1 against the surrounding text *and* a
  non-colour cue on hover and focus (WCAG 2.2 SC 1.4.1, technique G183); prefer
  the underline.
- **"View all" and similar text actions** read as actions: `Button ghost sm`,
  or a link styled as one, not underlined body text.

## 5. Tables that must stay tables

Box scores, standings and line scores are real comparisons, so keep `<table>`,
`caption` and `th scope` (A12, `ScrollTable`).

- **Default columns** are the approved ones; the rest come from the "More stats"
  toggle (§1). At 360 the default view must not scroll sideways. If it would,
  the default set is too big, so say so in the PR rather than shrinking type.
- **The first column sticks** (`position: sticky; left: 0` with a
  `--color-surface` background) whenever the expanded view scrolls.
- **Rows are at least 48 px**, and the whole row is one hit area (§3) when it
  leads somewhere.
- **Sorting**, when a finding asks for it, is a `button` in the `th` with
  `aria-sort` on the `th`, never a clickable `th`.

## 6. Numbers

- `tabular-nums` everywhere figures line up.
- The same decimals within a column. Percentages read `72.5%`, with no space.
- A figure and the same figure restated (a W–L record and its win %) are not
  both shown by default. The finding says which stays.
- Hierarchy comes from size and weight, never colour alone (`direction.md`).
