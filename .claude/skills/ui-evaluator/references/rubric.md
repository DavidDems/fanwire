# UI evaluator — rubric

Six lenses. Each lists what to check and the threshold that makes it a
finding. `measure.js` gives the numbers marked **(m)**; the rest you judge
from the screenshot and the walkthrough. Several lenses are Nielsen's
heuristics (visibility of status, match with the real world, consistency,
recognition over recall, aesthetic and minimalist design) put in fanwire's
terms.

## Severity

| | Meaning | Test |
|---|---|---|
| **P1** | A fan can't read or use it, or a main stats surface breaks an ADR 0050 rule | Would a fan give up, or ask how to do it? |
| **P2** | It works, but it's noticeably slow, crowded or hard to scan | Would a fan notice and be bothered? |
| **P3** | Polish | Only a designer would notice |

## R1 — Too much at once (compartmentalise)

- A row shows more than three figures by default (ADR 0050 item 7).
  **(m)** `tables[].medianFiguresPerRow`
- A panel holds more than 12 figures **(m)** `figures.busyPanels`, or the
  first screen holds more than about 25 **(m)** `figures.aboveFold`.
- A table has more than four columns at 360, or scrolls sideways in its
  default view **(m)** `scrollsSideways`, `pageScrollsSideways`.
- A list runs past 10 entries with no "more" or "view all" control
  **(m)** `longListsWithoutMore`. The top three to five with a way to see all
  is the target.
- Two figures that say the same thing (a record and a win percentage, a
  total and a per-game figure) are both shown by default.
- Secondary detail (splits, attempts, dates, rules text) sits at the same
  level as the headline figure instead of behind a tap.

## R2 — Hard to read

- A clickable stats row is under 48 px, or under 56 px with a second line
  **(m)** `rowsUnderMin`, `entriesShortOrPartlyClickable`.
- Figures in text under 14 px **(m)** `figures.inSmallText`, `smallText`.
- The figure a fan came for is not the largest or heaviest thing in its row
  ("scoreboard-crisp", `direction.md`), or it's muted.
- Figures in a column aren't right-aligned, use mixed decimals, or lack
  `tabular-nums` (columns that jitter).
- Names are truncated so two entries look the same, or a label wraps
  mid-figure at 360.
- Headers are abbreviations a casual fan won't know (GP, Brier, +/-) with no
  visible or hover explanation.

## R3 — What's clickable is unclear, or ugly

- A standalone link (row, card, list entry, heading) is underlined
  **(m)** `underlinedStandaloneLinks`. ADR 0050 item 4.
- A row or card leads somewhere, but only a small name inside it is the link
  **(m)** `rowsWithSmallLinkOnly`, `wholeEntryClickable: false`.
- A clickable row has no hover fill, no chevron and no focus ring. Hover it and
  tab to it.
- Something looks clickable (card styling, hover tint, team name) but isn't,
  or two lookalike entries behave differently.
- A whole-row link contains a second control (a nested link or button), so a
  tap's result depends on where it lands.
- An inline link in prose has no underline and no other non-colour cue
  **(m)** `inlineLinksWithoutUnderline`. This one points the other way: WCAG
  1.4.1 and ADR 0050 item 5.
- Targets under 24 px **(m)** `targetsUnder24px` (A6).

## R4 — Slow

Measure on a cold load; the live site is the honest number.

- Largest paint over 2.5 s (the Core Web Vitals "good" limit)
  **(m)** `speed.largestPaintMs`.
- An API call over 1 s **(m)** `speed.slowestApiMs`, or more calls than the
  view needs **(m)** `speed.apiCalls`.
- A skeleton or "Loading…" still showing after the content should be there
  **(m)** `speed.stillLoading`.
- Content jumps while loading (a table pushing the page down, a tab bar
  appearing late).
- A tab or filter switch that refetches what the page already has, or
  re-shows a skeleton for data that didn't change.
- Report a cause only when you saw it (the request in the network panel).
  Otherwise report the symptom and let the track diagnose it.

## R5 — Unintuitive

Walk these fan tasks where they apply; count clicks, note every hesitation.

1. How did my team do last night?
2. Who leads the league in points this season, and by how much?
3. Where does my team stand in its conference?
4. How is this player doing this season compared with last?
5. What did the model predict for tonight's game, and how good is it?
6. Where am I in the rankings, and what are my open picks?

Finding triggers:

- A task takes more than three clicks, or needs a back-and-forth.
- No obvious next step on a level (a dead end), or Back loses the place.
- A control's result surprises (a tab that navigates, a link that opens a
  dialog in one place and a page in another).
- An empty, loading or error state that doesn't say what happened or what to
  do.
- Nothing shows which view, season or filter is active.

## R6 — Inconsistent

- The same kind of thing is drawn two ways (leader cards and record cards,
  two different "view all" behaviours, two row heights for the same list
  type).
- One surface is fixed by a pattern another already uses well. Name the good
  one as the model.
