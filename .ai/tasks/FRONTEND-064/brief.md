# FRONTEND-064: the pick control in the upcoming-game card

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

Track 42 deliverable 4 (brief retired at launch; now `wiki/CodeContext/Modules/0x08l-frontend-predictions.md`, ADR 0049).
ADR 0040 item 13: picks live in the Schedule tab's card for a coming game,
with no Picks tab. Item 14: the buttons read "BOS +10" / "MIA +16" and are
named like "Pick Boston Celtics, 10 points if correct". ADR 0038: one pick per
user per game, changeable until the lock, its value fixed when it is saved.
ADR 0039 item 2: the lock is the server's, at tip-off, against the database
clock, so the client never decides a game has started. It shows what the
server said, and a 409 is the answer to a stale screen.

## Where things stand

- FRONTEND-062 put `UpcomingPrediction` (the "Our prediction BOS 64 %" group)
  in the upcoming card through `GameCard`'s `footer`, and `FinalPrediction`
  in the final card's link, both in `features/predictions/schedule.tsx`. This
  unit adds the control inside those two, so `SchedulePage.tsx` changes only if
  a prop is missing (it is allowed for that alone).
- An upcoming card is a plain `div` (no `to`): controls are allowed in it. A
  final card is one `Link`: only text goes in it, never a control.
- FRONTEND-061 gave `savePick`, `removePick`, `PickRefused.reason`
  (`started`, `rate_limited`, `unknown_game`, `failed`) and
  `invalidateAfterPick`, plus stubs for both writes in `src/test/predictions.ts`.

## Design (settled here)

**File.** `features/predictions/PickControl.tsx` (+ `PickControl.module.css`),
rendered by `UpcomingPrediction` under the forecast line, and the settled and
void lines rendered by `FinalPrediction` / `UpcomingPrediction`.

**Who sees what** (`useAccount()`, `auth/account.ts:43`):

| Account | Shown |
|---|---|
| `active` | the control |
| `anonymous` | the link "Sign in to pick" to `/sign-in`, `state={{ from: location }}` (what `SignInPage` reads, as `PostAction`'s `navigate` does) |
| `loading`, `deactivated`, `no-profile`, `unavailable` | nothing of the control; the forecast stays |

A deactivated account browses as a guest elsewhere (FRONTEND-012), but "Sign in
to pick" would be false for someone signed in, and its banner already offers
recovery. Settled here.

**States, from the API's `state` and `my_pick` (never from the clock).**

| State | Upcoming card | Final card (text in the link) |
|---|---|---|
| `open` | radios enabled; "Locks 7:30 PM ET"; "Remove pick" when picked | (cannot happen) |
| `locked` | radios `disabled`, the pick still checked; `Badge neutral` "Locked" | (cannot happen: a final game is never `locked`) |
| `settled`, pick `open` | (a settled game is final) | "You picked BOS" + `Badge neutral` "Locked" (settlement has not run yet; ADR 0049 item 4) |
| `settled`, pick won or lost | (a settled game is final) | "You picked BOS" + `Badge outline` "Won +14" or `Badge neutral` "Lost" |
| `void` | `Badge neutral` "Postponed, not counted" when picked, no radios | the same, when picked |

`settled` means the game is final, whether or not settlement has run, and
`my_pick` is never `void`: once settlement voids a pick, `my_pick` is null and
nothing shows. A final game whose pick was voided because the teams differed
shows nothing either. Until track 40, settlement runs by hand, so the
`settled`-with-open-pick row is the common case in dev.

With no pick, `locked` still shows the disabled radios and "Locked" (the
values stay readable); `settled` and `void` show nothing. A badge is the word,
never only the colour (A7). No new `Badge` variant.

**The radios.** `<div role="radiogroup" aria-label="Pick the winner">` with
two `<button type="button" role="radio" aria-checked aria-label=…>`, away
then home, matching the card's away-over-home. Visible text
`${abbreviation} +${points_if_correct[side]}`; name
`Pick ${team.name}, ${points} points if correct`. Not `Button` (its variants
are push buttons), styled in the module: `--target-min` tall, the checked one
with a 2 px `--color-action` border and weight 600, a forced-colours border.

**Keyboard**, the ARIA APG radio group: one tab stop (roving `tabIndex`, 0 on
the checked radio or the first, -1 on the other); arrows move focus and choose
(two radios, so any arrow goes to the other one); Space and Enter choose the
focused one. Choosing moves the pick, which is a save: that is the radio
pattern, and with two options an accidental arrow is undone by another.

**Lock time.** `lock_at` is an aware instant (unlike the schedule's naive
Eastern `date`), so format it with
`Intl.DateTimeFormat("en-US", { timeZone: "America/New_York", hour: "numeric",
minute: "2-digit" })` and replace U+202F (ICU's narrow space before "PM") with
a plain space: "Locks 7:30 PM ET". Never `parseISO` + `format` here: that
shows the viewer's zone. `features/schedule/days.ts`'s `easternStartTime` is the
schedule's and may not be imported (features don't import each other).

**Optimistic, with rollback.** TanStack Query v5's "optimistic update via the
UI": the checked side is `mutation.isPending ? mutation.variables :
my_pick?.side`. A failure ends the pending state, so the old pick comes back
with no snapshot. `onSettled` returns `invalidateAfterPick(queryClient)` so the
pending state lasts until the refetch lands (no flicker back). One copy of an
upcoming game is on screen (one day cell; it has no game page), which is why
this isn't the cache-patching of `features/feed/PostAction.tsx`.
`scope: { id: \`pick-${nbaGameId}\` }` queues a second choice behind the first.
One mutation hook handles both writes: variables `{ side: "home" | "away" | null }`,
`null` being a removal.

**Refusals** (copy exact):

- 409, `started`: "This game has started", then invalidate, so the card turns
  locked.
- 429, `rate_limited`: `RATE_LIMITED_MESSAGE` (`lib/messages.ts`, the posting
  paths' line; it names no window, and 300 picks an hour is ADR 0040 item 3).
- `unknown_game` and `failed`: "Your pick could not be saved. Try again."

Each in an `InlineAlert` under the control, cleared by the next choice.

**Focus after Remove pick.** The button disappears, so focus goes to the first
radio (a ref), not to `body`.

## Tests

`features/predictions/PickControl.test.tsx` (component, `renderWithAuth` from
`src/test/auth.tsx` for the signed-in and guest cases) and
`features/schedule/schedule-picks.test.tsx` (`renderAppAt("/schedule",
"member" | "anonymous")`, the clock and viewport as `SchedulePage.test.tsx`
sets them):

- names and text of both radios, `aria-checked` for none / home / away;
- each state's copy, and the disabled radios when locked;
- "Locks 7:30 PM ET" for an EST and an EDT `lock_at`, process in
  `Asia/Tokyo`; "Locks 12:00 AM ET" for `NOV_7_TIME_TBD`;
- a choice sends the body the stub records, checks at once while the stub is
  held (a deferred response), stays checked after;
- change and remove; choosing the checked radio sends nothing;
- 409: the alert, a second day read, then the locked state; 429 and 500: their
  lines, and the radios back as they were;
- keyboard with `userEvent`: Tab lands on the checked radio, arrows move and
  save, Space and Enter, Tab leaves;
- guest: "Sign in to pick" with `href="/sign-in"` and no PUT; deactivated:
  nothing;
- flag off: no radiogroup anywhere;
- the forecast line is still there after a pick;
- CSS: the target height, the checked border, the forced-colours block.

## Traps

- **Don't compute "locked" from `Date.now()` vs `lock_at`.** The fake clock in
  the schedule tests would make it pass for the wrong reason; the server's
  `state` and its 409 are the truth.
- **Two quick choices**: without `scope` the second PUT can reach the server
  first. Test it with a held first response.
- **`aria-checked` must reflect the optimistic side**, or a screen reader
  hears the old pick while the eye sees the new one.
- **A `disabled` button can't take focus.** On a 409 the focused radio
  becomes disabled when the refetch lands; the alert (`role="alert"`) is what
  is announced. Don't move focus.
- **The final card is a link.** Put no button, and no `role` that makes a
  control, inside it.
- `renderAppAt(..., "member")` already answers the shell's reads; the day stub
  and the write stubs are this test's.
- Roles as ever; run the frontend suite alone.

## Browser rows (ADR 0022), as PR-body steps

`backend-dev` with `PREDICTIONS_ENABLED=true`, forecasts from
`seed_dev_predictions.py` (PREDICTIONS-011) or track 41, signed
in as `fwtest1` (`dev-auth-setup.md` "Test accounts"), `npm run dev`:

1. Pick an upcoming game; reload: the pick is kept. Change it; remove it.
2. Keyboard only: Tab into the group, arrows switch the pick, the ring is
   visible and never under the header (A3, A5).
3. Set a test game's tip-off in the past in the local database (the way brief
   39's "Done" does), then choose on the stale card: "This game has started",
   then "Locked".
4. Reload the latest refresh with `scripts/load_nba_history.py --data-dir
   <refresh dir>` (or, for a test game, set its result in the local
   database): its final card shows "You picked …" and "Locked". Then run
   `docker compose exec backend-dev python scripts/predictions_run.py settle`:
   it shows "Won +N" or "Lost".
5. Signed out: "Sign in to pick" goes to sign-in and back to the schedule.
6. 360 and 1280, light and dark: the two radios fit the cell and are at least
   44 px tall (A6); 200 % zoom; forced colours shows the checked one (A20).
7. axe on `/schedule`, signed in, both themes and widths.
8. Flag off: the schedule is as on `main`.
9. Sign out at the end (the browser profile persists).

## Director follow-ups

- `FrontendUI/components-map-pages.md`: the Schedule page's upcoming card
  gains the pick control and its states; a row for `PickControl`.
- `FrontendUI/components-sports.md`: a "Picks" section (the radio group, the
  state table above, the badges used, the copy).
- `FrontendUI/components-shared.md`: `Badge`'s uses gain the pick states (no
  new variant).
- `FrontendUI/accessibility.md`: consider a statement for the pick radio group
  (one tab stop, arrows choose), and settle the A14 question in the report:
  the ADR 0040 item 14 name doesn't contain the visible "BOS +10".
- Fold `FRONTEND-064.ts` into `BASE` after merge.
