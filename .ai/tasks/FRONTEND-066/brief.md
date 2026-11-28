# FRONTEND-066: the Rankings page

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0038 item 4 sets the boards:

- month and season;
- global and following;
- a season "Beat the model" board;
- shared ranks;
- global minimums.

ADR 0040 item 1 fixes the minimums at 15, 50 and 10, and item 2 adds the
verified-email gate and its sentence. Item 15 puts the boards on a top-level
Rankings page, which `FRONTEND-065` linked from the nav. This unit is that
page.

## Design, settled here

**Route and template.** `/rankings`, lazy and public: a guest can read the
global boards, and only Following needs a session, which the contract also
says. It uses the ordinary page template at `--content-max`. Five narrow
columns fit 640 px, so the wide column isn't needed. The page needs a
`layout.md` §3 row (a Director follow-up).

**Why the address holds the state.** A shared link, Back and a reload keep the
board, as the Schedule's `?date=` and the Records tab's `?view=` do. Bars
replace the history entry (RecordsTab's rule), so Back leaves the page rather
than undoing a toggle.

**Periods.** The contract's keys are `2026-11` and `2026-27`. Both are
computed in US Eastern time, because a pick belongs to its game's ET tip-off
date (ADR 0038 item 4):

- `features/schedule/days.ts` already has `easternToday()`, and
  `seasonOf(day)`, where a season starts on 1 August;
- `periods.ts` wraps them, so no request is needed to know the current
  period;
- the month list runs back to October of the season's first year, because
  regular seasons tip off in October;
- on 1 to 30 September the current month is in the new season but before
  October, so the list holds only "This month".

**Beat the model is season-only** (ADR 0038 "A season Beat the model board"),
so it shows the season as text, not a one-option select.

**Net, not points, on Beat the model.** The board ranks by net wins
(`39-predictions-design.md` "Beat the model"). The table computes `won − lost`
itself and never reads `points` on that board, so it doesn't depend on what
`points` holds there.

**Ties.** Ranks are shared (1, 2, 2, 4), and a rank is tied when another
loaded entry has it. The visible "T-2" is `aria-hidden`, beside a
visually hidden "Tied for 2nd". That is brief 43's design note; the
alternative, an `aria-label` on a cell, is ignored by some readers.

**The viewer's row is pinned** in its own first `tbody`, so it is always
visible without scrolling the list. When it also appears in the list, that row
is marked the way `BoxScore` marks `?line=`: `aria-current="true"`, a tint, an
inset rule and a bold name, never colour alone.

**Qualifying.** "N more picks to qualify" is
`minimum − (me.won + me.lost)`. Settled picks are won plus lost; voided ones
never count (`39-predictions-design.md` "Leaderboards"). On Beat the model the
same sum counts disagreements, because `me` there holds only those picks.

**Verified email.** The backend's flag syncs from the ID token's
`email_verified` claim (ADR 0046 item 6), and the SPA reads the same claim
through `authService.emailVerified()`, as `AccountSettings` does. So the
sentence is the exact ADR text, "Verify your email to appear on the
leaderboard", linking to `/settings`, where the "Verify this account" card is.
It shows on global boards only: Following has no gate.

**The ghost row** is the honest baseline, "Our prediction, if it picked every
game" (brief 43). It is a row of the table, so it can be compared, but it is
not ranked and not a link. It sits where its points fall among the loaded
rows. `PREDICTIONS-010` fills `model_row`; until then it is null and nothing
shows.

**Flag off.** The leaderboards read answers 404, and the page shows the app's
Not found view, the same thing an unknown address shows. Typing `/rankings`
before launch reveals nothing.

## Contract notes (from `0x09-predictions.md`)

The contract is fixed by `PREDICTIONS-001`, and `PREDICTIONS-005` fills it.
Read the generated `schema.d.ts` for exact field names. This spec assumes
`entries[].user` carries `id` and `username`, `me` holds the viewer's
`{rank, points, won, lost, accuracy}` with `rank` null when unranked, and
`minimum` is null or 0 on Following.

How the API signals another page isn't in the brief's table. Use the
contract's has-more field if `0x09` documents one; otherwise compare against
the documented page size. Don't guess a number.

## Tests

- `RankingsPage.test.tsx`:
  - each control and its address param;
  - the defaults;
  - the request query per state;
  - columns on both boards;
  - T-2 and its hidden text;
  - the pinned row (ranked, unranked with N, unverified);
  - the ghost row's place (middle, end with no more pages, absent with more
    pages, absent on Beat the model);
  - both empty states;
  - the guest's Following message with no request;
  - loading, failure and Retry;
  - Load more's `before_rank`;
  - 404 renders Not found.
- `rank.test.ts`, `periods.test.ts`: pure functions, fixed clocks
  (`vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["Date"] })`, as
  `SchedulePage.test.tsx:83` does).
- `rankings-css.test.ts`: the module passes `test/module-css.ts`'s scanner
  (no raw colours, no px font sizes), and the ghost and current-row rules
  draw a border, not only a background.
- Fixtures in `test/rankings.ts`: a `leaderboardIs(...)` handler recording
  requests, typed by `GetResponseBody<"/predictions/leaderboards">`.

## Traps

- **Unhandled requests fail tests** (`setupTests.ts:187`). Every render needs
  the leaderboard handler, plus the availability read FRONTEND-065 gated the
  nav on.
- **`emailVerified()` is async.** Render the board first and the sentence when
  it answers, and don't block the table on it. `FakeAuthService` in
  `test/auth.tsx` controls it.
- **The rank of a tie across a page boundary** is unknown until the next page
  loads: the last row may read "4" and become "T-4" after Load more. That is
  accepted. Don't fetch ahead to find out.
- **`ScrollTable` takes the caption as its region name**, so a visually hidden
  caption still names the region. Pass the class through `captionClassName`.
- **The Period select needs its own id** (`useId`), as `SeasonSelect` does.
- **No team colours, no odds format, no "lock"** (ADR 0039). No prizes and no
  money words (ADR 0038 item 3).

## Browser pass

At 360 and 1280 px, light and dark, with the flag on in `backend-dev`, seeded
picks and `scripts/predictions_run.py settle`:

- every control;
- a tie;
- the pinned row, below and above the minimum;
- an unverified account;
- the ghost row once PREDICTIONS-010 has merged;
- Following as a guest;
- axe and forced colours.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/layout.md` §3: a `/rankings` row ("Controls plus table":
  `h1`, the Board bar, Period, the Scope bar, the minimum line, the table,
  Load more).
- `FrontendUI/components-map-pages.md` §5: a `features/predictions/RankingsPage`
  row.
- `FrontendUI/accessibility.md`: no new statement is needed. A12 (one
  `main`, `header` and Primary nav) and the existing table rules already
  apply.
