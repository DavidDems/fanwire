---
type: reference
---

# 0x08b — Frontend: auth and profile

**Agent-facing.** Part of [[0x08-frontend]] (index, cross-cutting contracts).

## Auth (`FRONTEND-002`)

`AuthService` is an interface; `CognitoAuthService` is one implementation of it
and **the only module under `src/` allowed to import the Cognito SDK**. Pages,
hooks and guards depend on the interface, so tests inject a double of it and
never mock the library: a suite that mocked the SDK would pin the mock and keep
passing after the real call signature changed. `src/auth/sdk-isolation.test.ts`
reads the tree from disk and enforces both halves, and that no module under
`src/auth/` branches on environment. Configuration differs, code does not, and
`App` is the single place that chooses the implementation.

- **`App` is the composition root**: it constructs the one service instance,
  calls `installTokenProvider` with it (feeding `getIdToken` into
  `api/client.ts`'s seam, re-read on every request so a sign-out lands on the
  next call), and mounts `AuthProvider` with the same instance *outside*
  `RouterProvider`: a session does not belong to a route.
- **The Cognito SDK loads lazily** (`FRONTEND-051`). `App` hands
  `CognitoAuthService` to `DeferredAuthService` as a dynamic import, so the
  SDK, its `buffer` polyfill and `@aws-crypto` become a lazy chunk, leaving the
  entry room under ADR 0041's raw cap (554.8 kB raw before, 465.5 kB after).
  The load starts in the constructor, at module load. A visitor who loaded the
  page as a guest does not wait for it: until the service is loaded,
  `refreshSession` and `getIdToken` answer `null` themselves.
- **An inline script in the built `index.html` starts what the entry would only
  ask for once it had run** (`firstLoad` in `vite.config.ts`, hand-over in
  `src/first-load.ts`, pinned by `src/test/auth-preload.test.ts`). It reads the
  SDK's `LastAuthUser` key. *Stored*: it preloads the auth chunk and that
  chunk's own static imports, found by the module they hold, never by a
  hard-coded hash (`FRONTEND-085`, `FRONTEND-089`), and asks the API nothing.
  *Not stored, at `/`*: it sends the guest's first `GET /feed`, and `apiClient`
  takes that answer instead of asking, once, and never for a request that
  carries a token. A guest gets no auth preload, because it competes with the
  entry for bandwidth. *Either, at the address of a page with chunks of its
  own*: it preloads exactly that page's scripts and stylesheets, once the entry
  has downloaded, so they travel while it runs and never delay it. The build
  reads the addresses from `routes.tsx` itself (`scripts/page-modules.ts`) and
  fails on a route it cannot read. A page behind a `Require…` guard is
  preloaded only for a stored session. The site sends no
  Content-Security-Policy; one that restricts scripts must allow this script
  by hash. The dev server has no such script.
- **`DeferredAuthService`**: every async method awaits the loaded service and
  delegates unchanged; an `AuthError` reaches the caller as the same object. `signOut()`
  stays synchronous: it runs at once when loaded, otherwise as soon as a load
  succeeds, before any call that waited on it. A failed load rejects its
  waiting calls and is not cached, so the next call retries and a dropped chunk
  does not leave the tab unable to sign in until a reload.
- **The router is `react-router-dom` 7** (`FRONTEND-016`, 2026-10-20), on
  React 18. Imports keep the `react-router-dom` name, which re-exports
  `react-router` in v7. v7's defaults are v6's `future.v7_*` flags, so none is
  set (`src/test/router-version.test.ts` keeps them out). Not 8: it needs
  React 19 and Node 22.
- **`useAuth().status` has three values.** `"loading"` is distinct from
  `"anonymous"`: collapsing them shows a signed-in user the sign-in page on
  every reload, and the guards render a `role="status"` rather than guess.
- **Session-bound queued work** captures `useAuth().captureSession()` when
  the action is chosen. Its token-free guard expires synchronously on
  sign-out, after a successful sign-in and when the provider's service is
  retired. A later session, including reauthentication of the same account,
  cannot reuse the prior guard. Already-issued requests may finish; their
  retired callbacks must not invalidate the next session's queries.
- **`GET /users/me` is one shared react-query entry** (`auth/profile.ts`,
  `PROFILE_QUERY_KEY`). Both guards read it, and `ProfileSetupPage` **awaits**
  its invalidation before navigating: with a 30s `staleTime` the cached 404
  that sent the user to the form is otherwise still believed, and the guard
  bounces them straight back. A guard never requests it without a session.
- **Protected routes include `/compose`, `/notifications`, `/history` and
  `/settings`.** `/`, `/search` and `/profile/:userId` stay public: the guest
  feed and profile views are read paths ([[0x01-users]]), and a guard on either
  is a regression. `/create-profile` is behind `RequireNewProfile`, which stops
  someone who already has a profile reaching it.
- **Cognito failures are translated to an `AuthError` carrying the provider's
  error name**, so a page decides which control a failure belongs on without
  importing the SDK. Two are routing states rather than field errors: an
  unconfirmed account goes to `/confirm`, and a throttled resend is an alert
  about no field at all.
- **Sign-in and Confirm never say whether an account exists.** The pool sets
  `preventUserExistenceErrors` (`infra/lib/auth-stack.ts`), so Cognito does not
  send `UserNotFoundException` there; neither page maps it, and if it ever
  arrived it would get the page's generic alert like any unmapped code.
- **No auth page renders the provider's own message** (ADR 0045). A code no
  control owns gets `pageAlert` (`frontend/src/auth/errors.ts`), through
  `splitFailure` on Sign-in, Sign-up and Confirm and directly on Confirm's
  resend and both reset steps: "There have been too many attempts. Please wait
  and try again later." for `LimitExceededException` or
  `TooManyRequestsException`, otherwise "Something went wrong. Please try
  again.", which is also `asAuthError`'s fallback for a non-Cognito throw.
- **Tokens are stored by the SDK's default `localStorage`**, accepted for v1.
  The trade-off is recorded, not hidden: anything that achieves script
  execution in the page can read the ID token. A cookie backend is a separate,
  larger decision, deliberately not invented here.
- **Password reset is native Cognito** (`AUTH-001`, ADR 0035). The browser
  calls `forgotPassword` and `confirmForgotPassword` through `AuthService`; the
  code goes only to the account's verified address. There is no backend route
  ([[0x01b-users-auth]]). `ForgotPasswordPage` is one route, two steps:
  - **Signed out first.** It renders nothing until `status` is `anonymous`; an
    authenticated arrival (Account details' Reset password, or a typed
    address) is signed out with `AuthContext`'s `signOut`, the profile query
    removed and the rest reset, so no code is asked for while a session exists.
  - **The request step** shows a static reminder in plain text, not an alert:
    a code goes only to a verified address, so an account that never verified
    its email cannot reset this way. A syntactically invalid address is a field
    error and calls nothing.
  - **One answer for every valid address.** Success, `UserNotFoundException`
    and `InvalidParameterException` (an unverified account) all reach the code
    step with "If an account with the verified email address … exists, a code
    has been sent to it." `LimitExceededException` and
    `TooManyRequestsException` show one too-many-attempts alert; anything else
    is "Something went wrong." The page never renders the provider's own
    message, so nothing says whether an account exists, is verified or was
    emailed.
  - **The code step** has Confirmation code, New password and Confirm
    password. A mismatch is a field error on Confirm password and calls
    nothing; `CodeMismatch`, `ExpiredCode` and `InvalidPassword` keep their
    field errors, and `UserNotFound` or `InvalidParameter` there read as a
    wrong code. Success goes to `/sign-in` with the address.
  - **Known limit.** Locally verified ID tokens cannot see a provider-side
    revocation, so a token issued before a reset stays valid until it expires;
    nothing here claims a reset ends other sessions. USERS-009's fencing covers
    deletion.
- **Sign-up has Confirm password too**, with the same rule (`errors.ts`'s
  `PASSWORDS_DIFFER`); optional email verification is unchanged.
- **Nothing logs or renders a token, the pool id or the client id.** The ids
  ship in the bundle and are not secrets, but a token is.
  `src/auth/no-secret-leak.test.tsx` sweeps all five pages for all three, and
  holds the Confirm password values and the reset code to component state: no
  console, storage, location or rendered text.
- **`date_of_birth` is sent by exactly one page** and never carried off it. Its
  own hint states that it is private; the age gate stays on the server (a
  Pydantic 422 naming `date_of_birth`), shown on that field in the server's own
  words rather than re-implemented here, because two copies of a rule drift.
- **The username rule is the same arrangement** (`FRONTEND-050`). The field's
  standing hint states USERS-010's rule; the server's 422 on `username` goes on
  that field in its own `msg`, next to the hint, with no banner. The page has
  no client-side copy of the rule (no regex, `pattern` or `maxLength`), so a
  rule-breaking name still goes to the server.

## Profile and follow (`FRONTEND-003`)

`/profile/:userId` is **one public route with two variants**, chosen by
comparing the path's id to the signed-in user's. The own-profile form edits
profile fields; account lifecycle controls live on the separate, guarded
`/settings` page.

- **Picks** (`FRONTEND-067`, → [[0x08l-frontend-predictions]]): both
  profiles show the season's record line (`PicksRecord`) right after
  `ProfileSummary`, and the own profile shows "Your picks" (`YourPicks`,
  `#picks`) between the date of birth and Settings. `ProfileSummary` still
  takes scalars only; with predictions off neither renders.
- **Posts**: both profiles end their body with a "Posts" section
  (`ProfilePosts`): the user's posts from `GET /feed/user/{user_id}`
  ([[0x06-feed]] Routes) as the feed's `PreparedPostNode` cards, newest first,
  20 a page with Load more. It is readable signed out and does not depend on
  following. Its infinite query sits under the feed cache root
  (`["feed", "user", userId]`), so a like, repost or delete on one of its cards
  patches it like every other list. Loading is its own `StatusLine` and post
  `Skeleton`; a failure is an `InlineAlert` with Retry; none is "No posts yet."
  On the own profile it follows "Your picks" and precedes Settings.
- **Date of birth is private, and the component tree guarantees it.**
  `OwnProfile` takes `MeOut` (which has the field); `PublicProfile` takes
  `PublicUserOut` (which does not). What they share, `ProfileSummary`, takes a
  username, two counts and the safe avatar rendering keys, **not a user
  object**, so it cannot render a field it was never handed: the public picture
  key (`USERS-004`) and saved avatar colours (`USERS-005`), never DOB or any
  other profile field. Its one optional `action` slot (`UI-008`) is filled by
  `PublicProfile` with `FollowButton`, putting the control in the header card;
  a slot for a control, never user data, so the guarantee stands. The follower
  count reads "1 follower" at one and "N followers" otherwise, and "N
  following" always (`FRONTEND-055`), both formatted by locale ("1,200
  followers"), like the feed's `countText` but without importing it
  (`FRONTEND-059`). The own profile's date of birth row says "Only you can see
  this" on screen. The alternative, one header taking a whole user and showing
  what it finds, is how the backend leaked this field before `PublicUserOut`
  was split off `MeOut` ([[0x01c-users-routes]]).
- **Three cache entries, and they stay three.** The viewed user is
  `["users", <numeric id>]`, a number because the generated schema's path
  parameter is one; `["users", "42"]` is a different entry that would refetch
  on every render without ever looking wrong. The follow set is
  `["users", "me", "following"]`. The caller's own profile stays on
  `PROFILE_QUERY_KEY`; this page adds no second `GET /users/me`.
- **Invalidation names exact keys.** `queryKey` is a *prefix* match, so
  `invalidateQueries({ queryKey: ["users"] })` would refetch every profile the
  session has viewed as collateral for following one person. Every
  invalidation here passes `exact: true`.
- **Follow is optimistic through react-query's mutation lifecycle.** `onMutate`
  cancels the two in-flight reads (a late one would overwrite the patch),
  snapshots both entries and patches them; `onError` restores the snapshot and
  raises a `role="alert"`; `onSettled` invalidates, because the server decides
  the counts and others may have followed meanwhile. **Rollback restores the
  follower count, not just the button**: the two things a user sees change.
  The count lives in the viewed profile's cache entry, so local state beside it
  is not an option; it drifts after the second interaction.
- **The follow set is read by `ProfilePage`, not by the button.** The button
  mounts last, so owning the query would start it only once the profile had
  arrived, and the button would spend that round trip telling someone who
  already follows them to "Follow".
- **An anonymous visitor sees the control and is sent to sign-in by it**,
  carrying `state.from` the way `routes/guards.tsx` does. No authenticated read
  (profile, follow set or write) is issued without a session, because a 401 is
  a failure this deliberately public route would have to explain away.
- **`PATCH /users/me` carries only the fields that changed.** The backend reads
  the body with `model_fields_set` semantics ([[0x01c-users-routes]]): an
  *absent* field is untouched, a field present as `null` is cleared, so sending
  every control would wipe whatever the user did not touch. Emptying the
  description is the one case for `null`: the user asking for it cleared.
  `username` and `date_of_birth` are not on `UpdateMeRequest` and are not
  editable here.
- **Profile avatars are two persisted colours, one rule on every surface**
  (`USERS-005`, which retired the eight presets). `Avatar` draws the username's
  first character, as typed (`Array.from`). No colours: the default, no inline
  style. An inner colour: `--team-inner-<key>` fill, `--team-outer-black` text
  (4.5:1 or more on every inner colour). An outer colour: a ring (`.ring`,
  2 px, 3 px at `lg`) in `--team-outer-<key>`; with no inner the text keeps its
  default. A processed picture renders as before, without the colours. Own and
  public profile summaries, feed authors, account search and the shell's
  account button all pass the two fields. The settings form's `Profile avatar`
  fieldset keeps its Preview and Save and has two `role="radiogroup"` groups,
  Inner colour and Outer colour, each None then `lib/teamColors.ts`' list:
  native radios (arrow keys), each a 44 px label with a swatch and the
  colour's name, wrapping at any width. The preview follows the pending
  choice; Save sends only the colour that changed (`null` for None); a failed
  save restores the saved pair. The two key types come from the palette, and
  `features/profile/avatar-palette-schema.test.ts` fails `npm run typecheck`
  if the generated schema's unions drift from them.
- **No profile-picture control here.** The upload widget belongs to
  `FRONTEND-004` (`MediaWidget`); a second uploader would be a duplicate media
  path ([[0x00-architecture]] Connection rule). `profile_picture_media_id` is
  never sent.
- **A profile that is not ready shows `ProfileLoading` (`FRONTEND-033`).**
  React Router navigates in a transition, and React keeps an already-revealed
  Suspense boundary's content during one, so behind `BackgroundRoutes`' shared
  boundary the previous page stayed on screen, with no feedback, until the
  profile chunk arrived. The profile route therefore has its own `<Suspense>`
  in `routes.tsx`: mounted fresh by the navigation, it shows its fallback at
  once, on a direct load too. `ProfilePage` renders the same component while
  its data is pending, so the chunk and data waits read as one, and a new
  `:userId` never shows the previous profile. `ProfileLoading` is a
  `role="status"` "Loading this profile…" line under an `aria-hidden` header
  card skeleton (shared `Skeleton` bars laid out as `ProfileSummary`, so the
  revealed card moves nothing); no heading, focus movement or animation. It
  has its own module because the route table imports it statically and
  `ProfilePage` must stay lazy. A failed read shows the existing alert with
  HistoryPage's secondary `Retry`, which refetches.
- **`AppLayout` links "Your profile" by id**, because the route has no fixed
  address for "me". It renders only for a visitor who has a profile, read
  through the same shared query gated on the same session the guards use, so
  the shell asks the API nothing until somebody signs in and never links to
  `/profile/undefined`.
