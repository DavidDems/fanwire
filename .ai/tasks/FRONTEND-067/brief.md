# FRONTEND-067: "Your picks" and the record line on the profile

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0040 item 16: a user's picks and record live on their profile, as the
record line "38–21 · 412 pts · vs our prediction 9–6" plus a picks list.
Brief 43 narrows the list to the user's **own** profile, and the contract
agrees: `GET /me/picks` is the only list, and another user's picks are visible
only through their record. Item 4 makes picks public after the lock, but there
is no per-user list route, so a public picks list would be a backend unit.
Not this one.

## Design, settled from the code

**Where things go.** `OwnProfile` today (`features/profile/OwnProfile.tsx:36-59`)
is `ProfileSummary`, the description, the private date-of-birth `dl`, then
`ProfileSettings`. `PublicProfile` is `ProfileSummary`, the description, then
"No posts yet.". This unit:

- puts `PicksRecord` right after `ProfileSummary` on both, so it reads as part
  of the identity;
- puts the Your picks section before `ProfileSettings` on the own profile,
  because picks are content and settings are chores.

`ProfileSummary` is **not** touched. Its file header explains why it takes
scalars only (the `date_of_birth` leak).

**Feature boundaries.** `features/profile` imports `PicksRecord` and
`YourPicks` from `features/predictions`, as `features/schedule` imports
`features/games/GameCard`. Neither imports the other's internals.

**The record line.**

- The season comes from `periods.ts` (FRONTEND-066), not from the profile.
- The `vs our prediction` part is dropped at 0–0, because "vs our prediction
  0–0" says nothing.
- No line at all for a user with no settled picks, so an empty record never
  looks like a bad one.
- A failed read shows nothing: it is one secondary line, and an alert on a
  profile for it would be louder than the information.

**States, one vocabulary.** A pick's state words are FRONTEND-064's (brief
42): "Locks 7:30 PM ET", "Locked", "Won +14", "Lost", "Postponed, not
counted". If FRONTEND-064 put them in a shared helper, reuse it. Otherwise
create `frontend/src/lib/pickState.ts` (granted) and have this list use it.
The rail card and the post card's preview (FRONTEND-068) need the same words,
and `lib/` (small shared helpers with no feature of their own, `0x08`) keeps
the feed from importing a feature folder for four strings. The lock time is shown in ET from the pick's `lock_at`, via
`easternStartTime`-style formatting (`features/schedule/days.ts:103`), never
silently in the browser's zone.

**`#picks`.** The `picks_settled` notification "links to the user's picks"
(ADR 0040 item 6), and the rail card links to the profile. So the address is
`/profile/<own id>#picks`. React Router doesn't scroll to a hash, so the
section focuses its own `h2` (`tabIndex={-1}`) when `location.hash` is
`#picks`. Focus scrolls, and the shell's `scroll-padding-top` keeps it clear
of the sticky header.

## Contract notes

Read `0x09-predictions.md` and the generated `schema.d.ts`. A pick item
(`MyPickOut`, as built) carries `id, nba_game_id, season, game_date, lock_at,
side, picked_team, opponent` (`TeamRefOut {id, name, abbreviation}`, both
null when the game is gone), `points_if_correct, model_prob, status,
settled_at`; no game state. Paging uses `next_before_id`.

No teams read is needed. The `state=` filter values are the contract's.
The tabs map Open to open picks (locked but unsettled ones included) and
Settled to won, lost and void. With no game state, the clock is the only
source for "Locks…" against "Locked", which is right here: a final game whose
pick is not yet settled reads "Locked", as on the schedule (ADR 0049 item 4).

## Tests

- `picks-record.test.tsx`:
  - the exact text;
  - locale points;
  - the vs part dropped at 0–0;
  - nothing at 0–0 overall, on 404, on 500 and while pending;
  - the request's `season`;
  - on own and on public profiles.
- `your-picks.test.tsx`:
  - the tabs and their requests;
  - each state's words at a fixed clock (before and after `lock_at`);
  - the row text;
  - no teams read, and "Game unavailable" when both teams are null;
  - Load more's `before_id`;
  - both empty states with the Schedule link;
  - loading, failure and Retry;
  - 404 renders nothing;
  - `#picks` focuses the heading, and no hash leaves focus alone.
- `profile-picks.test.tsx`: through `renderAppAt`, the own profile's order
  (summary, record, description, date of birth, Your picks, settings) and the
  public profile's (summary, record, description, no picks section).
- Fixtures: `test/my-picks.ts` (`myPicksAre`, `recordIs`, recording requests).

## Traps

- **Every profile render now makes a record read.** The existing profile
  tests stay green only because FRONTEND-065 made `*/predictions/*` answer 404
  by default. If that default is missing, add it to `test/predictions.ts` and
  don't touch the profile tests.
- **`ProfilePage` is lazy and has its own `Suspense`**
  (`routes/routes.tsx:151-158`, FRONTEND-033). Don't move the record read
  into `ProfilePage`'s "is this me?" gating: it would delay the profile's
  first paint. The record line appears when it answers.
- **The own profile's id** is `account.profile.id` (`ProfilePage.tsx:44`).
  `YourPicks` needs no id, because `/me/picks` is the caller's.
- Dates: `game_date` is an ET date, not an instant. Use `parseISO` and
  `format`, as `OwnProfile.formatDateOfBirth` explains, or a viewer west of
  Greenwich sees the day before.

## Browser pass

At 360 and 1280 px, light and dark, with the flag on in `backend-dev`:

- the record line on own and public profiles;
- Your picks with open, locked, won, lost and void rows;
- Load more;
- `/profile/<id>#picks` from the address bar;
- the flag off: profile unchanged;
- axe and forced colours.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/layout.md` §3, the `/profile/:userId` row: the record line under
  the header card, and on the own profile the Your picks section before the
  Settings card.
- `FrontendUI/components-map-pages.md` §5: `features/predictions/PicksRecord`
  and `YourPicks` rows.
