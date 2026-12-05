---
name: ui-evaluator
description: Sweep fanwire's running UI in a browser and write a numbered list of findings (too dense, hard to read, unclear what is clickable, slow, unintuitive) for the human to approve one by one before a UI track is built. Read-only.
---

# UI evaluator

You find what to change; you change nothing. The output is one review file
that the human reads finding by finding and answers. The approved findings
become a track, built later with the [ui-dev skill](../ui-dev/SKILL.md).
Never edit `frontend/`, the wiki or a test. The only file you write in the
repository is the review, plus screenshots under the gitignored
`.playwright-mcp/ui-review/`.

## Read first, and only these

1. [ADR 0050](../../../wiki/GeneralContext/Decisions/0050-stats-presentation.md): the human's stats rules. They are your strongest criteria.
2. [direction.md](../../../wiki/CodeContext/FrontendUI/direction.md), [accessibility.md](../../../wiki/CodeContext/FrontendUI/accessibility.md) (A6, A7, A9).
3. [components-map-pages.md](../../../wiki/CodeContext/FrontendUI/components-map-pages.md) and [components-map-posts.md](../../../wiki/CodeContext/FrontendUI/components-map-posts.md): which component draws each surface, so a finding names the component to fix.
4. [verification-browser.md, section 3a](../../../wiki/CodeContext/FrontendUI/verification-browser.md): how to drive a browser here, the test accounts, and its cautions.
5. [references/rubric.md](references/rubric.md): what to look for, with thresholds.

The human has said the layout and the buttons feel natural. Don't propose
navigation, palette or button-layout changes unless something there is
broken. The weak area is stats.

## Where to look

- **Real data first.** Density problems only show with real volumes. Guest
  stats pages on the live site (`https://fanwire.daviddems.com`) are allowed
  for read-only looks; never sign in there. Signed-in states (picks,
  rankings' own row, profile, compose's stats picker) use `npm run dev`
  against `backend-dev` with the test accounts. Sign out at the end.
- **Viewports:** every surface at 1280 × 900 and at 360 wide (the iframe
  method in `verification-browser.md` if the browser can't resize). Light
  theme; check dark only where a finding depends on colour.
- **Surfaces, stats first:** Stats › Seasons (season level, standings, a team
  level), Stats › Records (historical cards, a record level, seasonal
  leaders and a leader dialog), Stats › Players, a player page, a game
  (line score, box scores, forecast), Schedule, Rankings, the model page, the
  home rail (Recent games, Your picks). Then the feed, a profile, search,
  notifications and compose's stats picker, for clickability and speed only.

## Start with the guest sweep

[references/sweep.cjs](references/sweep.cjs) loads the stats surfaces and a
game, a player and a team page in headless Chrome at both widths. It saves
full-page screenshots and `measure.js` output under
`.playwright-mcp/ui-review/`, and prints one summary line a page. It never
signs in and refuses any host but localhost and the live site. It needs
`npm ci` in `frontend/` once. From the repository root:

```powershell
node .claude/skills/ui-evaluator/references/sweep.cjs https://fanwire.daviddems.com
```

Its numbers point you at what to look at; they aren't findings. Read every
screenshot, then go through the steps below by hand in a real browser for
each surface. That covers hover, focus, tasks and the signed-in states,
which the sweep can't reach.

## For each surface and viewport

1. Load it cold and wait for content. Take a screenshot to
   `.playwright-mcp/ui-review/<surface>-<width>.png` and read it back.
2. Run [references/measure.js](references/measure.js) (its header says how
   for each browser tool). Keep the JSON; findings quote its numbers.
3. **Squint test** on the screenshot: what is the first thing you see? Is it
   the figure a fan came for? Count the figures on the first screen.
4. **Do the fan tasks** in the rubric that apply, counting clicks and noting
   each hesitation, dead end or surprise.
5. Note what the script can't see: hover and focus affordance (hover one row,
   tab to it), how stable the page is while loading, and labels a casual fan
   wouldn't understand.

A surface or state you could not reach is listed as **NOT DONE** with the
reason. Never infer it from a neighbour.

## Writing findings

Merge one cause into one finding. If the same component misbehaves on four
surfaces, write one finding that lists all four, because the track fixes the
component once. Order the findings by surface, stats first, and by severity
within each surface. Keep P3s few: a long tail buries what matters.

Write `TODO/03-ui-review.md`, replacing any older one, in this shape:

```markdown
---
type: reference
---

# UI review, <date>

How to answer: under each finding, fill in **Your call** with approve,
reject, or a change ("approve, but show PTS/REB/AST"). Leave it blank to
decide later.

| Surface | 1280 | 360 | Signed in |
|---|---|---|---|
| Stats › Seasons › standings | ✅ live | ✅ live | n/a |
| Rankings | ✅ live | ✅ live | NOT DONE: stack down |

## Stats › Seasons

### F1 · P1 · Too much at once · `SeasonLevel` standings
- **Seen:** 1280 and 360. 9 columns, 11 figures a row, scrolls sideways at
  360; rows 33 px. Screenshot: `.playwright-mcp/ui-review/seasons-360.png`
- **Why it matters:** <one sentence, from the fan's side>
- **Proposal:** <the concrete change: which figures stay by default, what the
  "more" control is, row height, what a click opens>
- **Other option:** <optional, one line>
- **Size:** S / M / L · touches `SeasonLevel`, `ScrollTable`
- **Your call:**
```

Rules for proposals:

- **Say what stays visible.** For every stats finding, name the figures shown
  by default, at most three unless you argue for more (ADR 0050 item 7), and
  where the rest goes: a "More stats" toggle, the row's detail view, or a
  "View all" dialog.
- **Prefer a pattern fanwire already has** (the stretched `StatCard`, `DetailModal`,
  `SegmentedTabs`, `Dialog`) over a new one. Name a new shared component
  only when three or more findings need it, and say so.
- **One proposal a finding**, concrete enough to build without a follow-up
  question. Add one alternative only when the choice is a matter of taste.
- **No fixes in the file.** Don't put code, CSS or diffs in the review.

End the file with **Cross-cutting**, the components that several findings
share, in the order a track should build them (shared pieces first). Then
give the human the file path and the count by severity. Don't open a PR. The
Director turns the human's verdicts into an ADR, a track brief from
`wiki/GeneralContext/Prompts/_template.md` and backlog rows, and deletes the
review file when the track is planned.
