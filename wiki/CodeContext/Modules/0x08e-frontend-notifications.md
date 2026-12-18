---
type: reference
---

# 0x08e — Frontend: notifications

**Agent-facing.** Part of [[0x08-frontend]] (index, cross-cutting contracts).

## Notifications (`FRONTEND-006`)

`src/features/notifications/`, wired at `/notifications` behind `RequireAuth`.
The page owns the list and the clear mutation; the row owns its actor; the
preference is its own component. Clearing is a soft delete on the backend
([[0x05-notifications]]) and **nothing here exposes that** — from the UI it is a
204 and the entry is gone.

- **The list and the preference are sibling cache keys**, `["notifications",
  "list"]` and `["notifications", "preference"]` — *not* the preference nested
  under a list at `["notifications"]`. `queryKey` is a prefix match, so the
  nested spelling makes every clear cancel and refetch the preference, and is
  correct only for as long as nobody forgets `exact: true`. Two disjoint keys
  make that wrong turn unavailable rather than merely discouraged. Every
  invalidation still passes `exact: true`, the way `FRONTEND-003`'s follow
  control does.
- **The actor is read under `["users", <numeric id>]` — deliberately the same
  entry `features/profile` reads a viewed user from**, so opening a profile from
  a notification finds it warm. The key is *redeclared* rather than imported: a
  feature folder never reaches into another feature's internals, and a
  two-element array is a smaller cost than that coupling. The id is a number,
  because that is what the path parameter is in the generated schema.
- **The actor is a query per row, and that is what makes it one request per
  actor.** react-query deduplicates by key while requests are in flight and
  serves the rest from the entry, so ten rows from one actor issue one
  `GET /users/{user_id}`. A `useEffect` fetch per row renders exactly the same
  thing and issues ten — which is why the test counts requests rather than
  asserting on what is rendered.
- **The clear mutation lives on the page, not the row, and its rollback is a
  snapshot.** The row unmounts the instant the optimistic patch lands, so a
  mutation owned by it would take its own `onError` and its failure message down
  with it, and the entry would reappear with nothing saying why. `onError`
  writes the snapshot array back *verbatim*: restoring as `[...remaining,
  cleared]` puts the entry at the end, which is also what a naive
  refetch-on-error produces, and an entry that reappears somewhere else reads as
  a second bug rather than as a failure that was undone. The tests clear the
  **middle** of three rows for exactly this reason — clearing the last one cannot
  tell the two rollbacks apart.
- **Where an entry points is decided by its `type`, never by `reference_id`
  alone.** On a `follow`, `reference_id` *is* the actor's user id
  ([[0x05-notifications]]), so a row that sent every `reference_id` to `/posts/`
  would link to a post whose id is really a user's and look entirely plausible.
  `reference_id` is nullable, so a reply or repost without one reads the same
  with plain text where the link would be.
- **A reply, repost or like links to `/posts/{reference_id}`**, the thread modal
  (`FRONTEND-010`, [[0x08g-frontend-thread]]). The address mirrors the API's own
  `/posts/{post_id}` and the `/profile/:userId` convention. A like reads "<actor> liked your post." (ADR 0055).
- **An unrecognised `type` renders a generic entry.** The switch could be written
  exhaustively — `NotificationType` is the closed set `follow | reply | repost | picks_settled | like`
  and the compiler would agree — but the bundle outlives the contract it was
  built against. A list that throws on one row takes down the rows it *does*
  understand, and one that renders nothing is indistinguishable from a broken
  fetch.
- **The email toggle is a native checkbox, disabled and captioned when the server
  says email is not available** (`NOTIFICATIONS-002`).
  `email_available` ([[0x05-notifications]]) decides, so the frontend holds no
  knowledge of the deployment and nothing needs removing when email is switched on.
  When false, the box still shows the stored position, which most members will see
  ticked because the default is on, and the caption goes through `Field`'s
  `hintText` and `describeField(id, { hint: true })`, so it is the control's
  accessible description. No interaction sends a `PUT`. The optimistic patch
  spreads the previous value, so a write in flight can't lose `email_available`
  and read as unavailable. `EmailPreference` uses `Field`'s checkbox layout
  (`FRONTEND-053`), which puts the hint on its own line under the row and sets
  `cursor: pointer` only while the box is enabled; both are now `Field`'s.
  Native over `role="switch"`: focusable, space-operable and
  readable by assistive technology with no code. Request failures are a
  `role="alert"` beside the field rather than `Field`'s own message slot, which
  is the split `FormField` documents.
- **The page re-decides nothing about who may see it.** `RequireAuth` in the
  route table is the one place that answers that; a second check here would be a
  second answer free to disagree with the first, and its "not signed in" branch
  would be unreachable. `ProfilePage` gates because *its* route is public — this
  one is not.
- **The preference card is there from the first render** (`UI-007`):
  `EmailPreference` renders its loading and failure lines inside the same
  one-row `Card` as the checkbox, so the list below doesn't jump when the read
  lands. The checkbox sits before its label through `Field`'s own checkbox
  layout (`layout="checkbox"`, `FRONTEND-053`), in DOM order as well as on
  screen; `.preference` is only the card's column of field and alert, and no
  rule in `Notifications.module.css` reaches into `Field`'s markup.

**`picks_settled`** (`FRONTEND-068`, ADR 0040 items 6–7): the row makes no actor read and is one link, to `/schedule?date=<picks_day>` (its game day) or, on a row from before the day existed, to `/profile/<recipient>#picks`, worded by `picksSettled.ts`'s `picksSettledText` as exactly "Your picks: 6-4" (correct then wrong; voids and points are not shown, brief 52 decision 8). A lone void reads "Your pick was not counted: the game was postponed." (the API names no teams for it, so not the ADR's "for BOS–MIA"); voids alone, "Your picks: 2 not counted: the games were postponed." Its Clear is "Clear this notification about your picks".

**The bell** (brief 52) is a header control, not a nav item. `AppLayout`
  renders `NotificationsBell` after the header's Search and before the Account
  menu, for an active account only, at every width and whatever
  `usePredictionsAvailable()` says; the nav has no Notifications item (Search
  is its one sidebar-only item). The badge counts uncleared notifications:
  the length of `GET /notifications`, the list `NotificationsPage` reads
  (`NOTIFICATIONS_QUERY_KEY`, uncapped, so no count endpoint), shown as `1`-`5`
  or `5+`, hidden at zero. Every active-account page load now reads that list
  once; its code moved from the lazy `NotificationsPage` chunk into the entry
  (`bundle-budgets/BRIEF-52-D2.ts`).

**The dropdown** (brief 52, deliverable 3): the bell is a button
  (`aria-haspopup="dialog"`) that opens `NotificationsDropdown` in the shared
  `Popover`, under it; the bell lazy-loads that file on the first press. Title
  "<N> Notifications" (`1 Notification`, `99+` above 99, plain `Notifications`
  at zero), the first five of the list as `NotificationRow`s (each with its own
  Clear), then **Clear all** and **View all** (`/notifications`). It reads
  `NOTIFICATIONS_QUERY_KEY`, so opening it revalidates the one entry the bell
  and the page share. `useClearNotifications` is the page's clear and
  `POST /notifications/clear` ("Clear all": every uncleared row, not only the
  five): optimistic, a snapshot rollback, one failure line. A link press, a
  route change, Escape (focus to the bell), a press or focus outside close it.
  `components/ui/Popover` is the shared panel (not `Menu`, an action list): a
  non-modal `dialog` in the top layer under its anchor, 24rem and at most the
  viewport less `--space-2` each side.

**Checked in a browser (2026-12-18, Playwright MCP, Chromium, local build, 7 then 102 rows).** Bell badge "5+" (white on `--color-notify`, 4.98:1), title "7 Notifications", "99+ Notifications" at 102, "1 Notification" at one. Five rows, newest first, with the right links (profile, `/posts/1`, `/schedule?date=<day>`; the picks link landed on that day, no alert). Panel 384 px wide and end-aligned on the bell at 1280; at 360 px it fills 8–352 px with no overflow. Escape closes it and focus returns to the bell. Clear all emptied it and the bell, and the database agreed. Dark text 10.4:1. **Open finding:** under forced colours the badge loses its fill, so "5+" sits over the bell glyph (still legible); it needs a forced-colours border or a place off the icon.
