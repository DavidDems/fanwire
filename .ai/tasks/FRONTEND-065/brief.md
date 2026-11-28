# FRONTEND-065: Rankings in the nav, Notifications in the phone header

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0040 item 15 amends ADR 0017's nav bullet: a top-level Rankings page, a
phone bar of Home, Schedule, Rankings, Stats, Sign out (five cells, no
hamburger), Notifications as a header icon left of the avatar, and a sidebar
that lists every item. This unit changes the shell only. The page behind
`/rankings` is `FRONTEND-066`, so until that merges the link opens the app's
Not found view. That is harmless, because in production the item is hidden
while `PREDICTIONS_ENABLED` is off.

## Design, settled from the code

**One nav, and its DOM order.** `layout.md` §1 still holds: one
`<nav aria-label="Primary">` that never changes shape between widths, moved by
CSS. A single DOM order has to serve both the bar and the sidebar, so:

| Width | Shown, in order |
|---|---|
| < 40em (bar) | Home, Schedule, Rankings, Stats, Sign out |
| from 40em (sidebar) | Home, Schedule, Rankings, Stats, Search, Notifications, Sign out |
| header, < 40em | brand … Search, Notifications, Account menu or Sign in |
| header, from 40em | brand … Account menu or Sign in |

Schedule moves before Stats (the ADR's bar order). Search and Notifications
keep their place before Sign out and become the two `sidebarOnly` items.
Nothing is reordered by CSS: a visual order that differs from the DOM order
breaks the tab order (WCAG 2.4.3).

**What is DOM and what is CSS.**

- DOM changes:
  - the Rankings `<li>` (gated, below);
  - Schedule's `<li>` moved before Stats;
  - `itemClassName={styles.sidebarOnly}` on Notifications' item;
  - a second header link, Notifications, after the header Search.
- CSS only:
  - the header Notifications link takes the header Search's look, so share
    one class (renaming `.headerSearch`, which no test names, is fine);
  - it is `display: none` from 40em, as `.headerSearch` is at
    `frontend/src/routes/AppLayout.module.css:245`;
  - `.sidebarOnly` already hides on phones and shows from 40em
    (`:160`, `:273`).

**The second exception to `layout.md` §1.** The ADR makes Notifications a
second "two links, one shown" pair beside Search. That is the Search pattern
again, decided by the human, not copied by choice. The rule that keeps the
tests green is unchanged: jsdom sees both links, so every query is scoped with
`within()`.

**Rankings is gated on availability.** Brief 42's switch makes the UI render
nothing for predictions while the API answers 404, so production looks the
same until `INFRA-012`. A nav item is part of that. Use FRONTEND-061's switch
as `0x08l` names it. If it has no app-wide read, add `usePredictionsAvailable()`
to `features/predictions/api.ts`:

- `GET /predictions/model`; 200 means available, and 404 or an error means not;
- the key FRONTEND-063's record page uses, so opening that page costs nothing
  more;
- `retry: false` and `staleTime: Infinity`, so it is one request per app
  load.

The gate stays after launch: it is also the kill switch if the flag is turned
off again. Cost: on a cold load the bar shows four cells, then five once the
read answers. That shift is accepted.

**No unread badge.** The track brief and the caller asked for "the
notification badge in the header", but there is nothing to count:

- `NotificationOut` has no read or seen field;
- `backend/app/notifications` has no unread route;
- a notification is only ever "cleared".

A badge needs a backend read-state unit first. That is an open question for
the human, not part of this unit. The header link is the bell icon and its
hidden label.

**Who sees the header Notifications link.** The same visitors who see the
nav's Notifications item today, guests included: `/notifications` is behind
`RequireAuth`, which sends a guest to sign in. Nothing changes there.

## Tests (the test agent's; listed so the Manager can check the red commit)

Pinned link names change only in:

- `routes/AppLayout.test.tsx`:
  - `NAV_ITEMS` (190-199);
  - the aria-current `CASES` (420-433), plus `/rankings` → "Rankings";
  - the count at 449 and the order at 469 follow `navNamesFor()`;
  - the header-ends cases (1256-1290): the end group now has one more child
    on phones.
- `routes/sidebar-nav.test.tsx`:
  - `NAV_LINKS` (138-143);
  - "are Home, Stats, Schedule, Search, Notifications…" (211);
  - "six list items" (225) and "five list items" (244);
  - the header tests (341-410), where the tab order becomes brand, Search,
    Notifications, last, and `/sign-in` becomes brand, Search, Notifications;
  - "below 40em" (987, 1021);
  - "from 40em… all six items" (1029, 1046).
- `routes/schedule-nav.test.tsx` 55-95: the sidebar order, and the
  sidebar-only filter becomes `["Search", "Notifications"]`.
- `routes/compose-modal.test.tsx` 735-750.
- `components/ui/icons/icons.test.tsx`: trophy added to `ICONS`, and line
  129's "nineteen" becomes "twenty".

New in `routes/rankings-nav.test.tsx`:

- the gate: absent while pending, on 404 and on 500; present on 200;
- `href="/rankings"` and the trophy icon;
- the header Notifications link: `href`, icon, `aria-current` on
  `/notifications`, and `display: none` from 40em, resolved with
  sidebar-nav's CSS reader.

Tests that need predictions on `server.use` a 200 for the availability read,
through a helper in `test/predictions.ts`.

## Traps

- **Unhandled requests fail tests.** `setupTests.ts:187` listens with
  `onUnhandledFrame: "error"`, and `test/harness.test.ts:265` forbids loosening
  it. The availability read runs in every app-route render, hundreds of
  tests, so `test/server.ts`'s defaults must answer `*/predictions/*` with 404
  unless FRONTEND-061 already did. Check first and don't add a second one.
- **Entry budget.** `AppLayout` is in the entry, so whatever
  `features/predictions/api.ts` statically imports joins the entry. If
  FRONTEND-061's `api.ts` is large, put the availability read in a small
  module of its own (`features/predictions/available.ts`, granted). Don't blow
  the 1 kB.
- **`schedule-nav.test.tsx` reads `styles.sidebarOnly`** by name: keep that
  class name.
- **The sidebar-nav CSS resolver** pins the computed `display` per width
  without fixing selector names. The header Notifications link needs the same
  `display: none` from 40em as Search, or its "from 40em" rows fail.
- Phone width: at 320 px the header holds the brand, two 44 px links and the
  avatar. Check it in the browser pass at 320 and 360, including 200% text.

## Browser pass (`verification-browser.md`)

At 320, 360, 768, 1032 and 1280 px, light and dark, with `backend-dev` and the
flag on and then off:

- the bar's five (or four) cells;
- the header icons' order;
- the sidebar's seven items and their labels from 860 px;
- the current-page bar on `/rankings`;
- no overflow;
- forced colours.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/layout.md`:
  - `layout.md` §1: the exception is now two pairs, Search and Notifications (ADR 0040
    item 15). Keep "don't copy this pattern" for anything else;
  - `layout.md` §2: the diagram, the nav's item list and per-width cells, and the
    header's end list;
  - `layout.md` §3: a `/rankings` row (with FRONTEND-066).
- `FrontendUI/components-map-pages.md`: the `routes/AppLayout` row (item
  order, the gate, the header Notifications link).
- `FrontendUI/components-shared.md` §3: the icon count (twenty), a Rankings
  row (`trophy`, nav), and the Notifications row now "nav (sidebar) and the
  header's link on phones".
- `wiki/GeneralContext/Decisions/0017-navigation-and-home-rail.md` already
  points readers to ADR 0040 through 0040's own text. Add a one-line
  "Amended by ADR 0040 item 15" note to its nav bullet if the docs graph
  wants the back-link.
