# FRONTEND-068: the rail card, the picks_settled row, sharing a pick, the pick preview

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

The last UI unit of brief 43 has four small parts, each tied to an ADR:

- **The rail card:** ADR 0040 item 17.
- **The settled notification's words and target:** items 6 and 7.
- **Sharing a pick as a post:** ADR 0046 item 7, built by `POSTS-011`.
- **The post card's preview:** ADR 0030's attachment shape.

They are one unit because each is a few lines over the API that 39 built,
plus NOTIFICATIONS-003 and POSTS-011, and they share the pick state words.
It runs before the rest of tracks 40 and 41 (ADR 0049). If the Director prefers, split it
into 068a (the card and the row) and 068b (Share, compose and the preview).
The criteria divide cleanly at "Share".

## Design, settled from the code

**The card counts; it doesn't list.** `GET /me/picks` answers newest first and
pages, so a user who has picked next month's games would push this week's off
the first page. The card reads `GET /predictions/games` for today to Sunday
(ET) instead. Each game carries `my_pick` and `state`, so "open picks this
week" is an exact count from one bounded read, and no team names are needed.
The month rank reuses the board read and the `ordinal()` FRONTEND-066 built.
"This week" ends on Sunday, so on a Sunday it is today alone. Past days of the
week can't hold open picks, so starting at today loses nothing.

**Card placement and keyboard order.** The card goes inside the existing
`<aside>`, after `SearchRail` and before Recent games. "Skip to search"
(`FRONTEND-056`, `accessibility.md` A11) still lands on the search box, and
the card comes after it. The card is lazy, as `RecentGames` is
(`HomeView.tsx:13-17`), so the entry doesn't grow by the card. It reads the
account through `ShellAccountStatus`, which the shell provides precisely so
that what renders inside it adds no profile-query observer
(`AppLayout.tsx:42-48`). The own id for the "All your picks" link comes from
the same place. If the context holds only the status, the card may call
`useAccount()` once; the profile query is already warm.

**The notification row.**

- **No actor.** A `picks_settled` row has no actor to show, so the actor
  query is disabled for it. Ten rows asking for `GET /users/<own id>` would be
  waste.
- **Its target is `recipient_user_id`**, the own id, already in the row, so
  there is no extra read.
- **Words are a pure function** with a test per case:
  - won and lost with no void;
  - with one void;
  - with two voids;
  - one void alone;
  - several voids alone;
  - negative points;
  - ±1 point.
- **Several voids alone** is the one case ADR 0040 doesn't word. The default
  here, "Your picks: 2 not counted: the games were postponed.", is listed as
  an open question.
- **Postponed is the only reason given** for a void, as item 7 words it.
  Settlement also voids a final with other teams or a game not final 96 h
  after its lock (`39-predictions-data.md` "Settlement"). The fixed word
  "postponed" covers what users see, and the human can ask for more.

**Share.** Only the author's own picks can be shared, and not void ones
(`validate_pick_link`). "Your picks" lists exactly the own picks, so Share
lives on its non-void rows. The compose address follows FRONTEND-013's
contract:

- the form is `?link=pick&ref=<pick id>&game=<nba_game_id>`;
- `game` already exists as a link parameter for `player_game`, which needs it
  to find the line;
- a pick needs it for the same reason: there is no single-pick read, and
  `GET /predictions/games/{nba_game_id}`'s `my_pick` is how the address is
  checked before anything is attached ("the address can never attach what the
  picker could not", `attachmentReads.ts:201-211`).

The server checks again at post time, and its refusal codes get their own
messages.

**The preview** sits in `features/feed/previews/` and is typed from the
generated schema, like the other three. The feed never imports
`features/compose`, `features/games` or `features/players`. The state words
come from the one helper FRONTEND-067 settled (`lib/pickState.ts` unless
FRONTEND-064 already had one), so the card, the row and the preview never
disagree. A pick is previewed live (`pick_previews`), so a shared open pick
later shows "Won +14". "Pick unavailable" covers a null preview. A deleted
post already shows the deleted placeholder and no preview
(`deleted-placeholder.test.tsx`).

## Contract dependencies (check before starting)

- **NOTIFICATIONS-003's payload (settled with its spec writer).** A
  `picks_settled` row's `NotificationOut` carries a `picks` object
  `{won, lost, voided, points, void_nba_game_id}` (null on the other types),
  stored in typed columns `picks_won`, `picks_lost`, `picks_voided`,
  `picks_points` and `void_nba_game_id`. For item 7's lone void the row names
  the game by `void_nba_game_id`; resolve its teams through the predictions game
  read (`GET /predictions/games/{nba_game_id}`), never from `/me/picks`. If the
  landed schema differs, follow `schema.d.ts` and say so in the PR.
- **POSTS-011's regeneration.** When POSTS-011 adds `pick` to the `data_link`
  union and the drift job regenerates `schema.d.ts`, these stop
  type-checking:
  - `copyDataLink`'s switch (`dataLink.ts:34-41`), which has no default;
  - `LinkPreview`'s switch.

  POSTS-011 had to leave some placeholder. Replace it here, and read its PR to
  see what it did.
- **`my_pick.id`** is in `GET /predictions/games/{id}`'s answer (confirmed
  against track 39's schema), so the address check compares it directly.

## Tests

- `picks-this-week.test.tsx`:
  - counts at fixed Saturday, Sunday and Monday clocks;
  - the `date_from` and `date_to` sent;
  - singular and plural;
  - none, with the Schedule link;
  - rank, tie, unqualified and unverified lines;
  - both links;
  - 404 renders nothing;
  - loading and failure with Retry;
  - a guest and a deactivated account make no request.
- `home-rail-picks.test.tsx`: at 1280 px (`stubViewport`), the `<aside>`
  order is search box, card, Recent games; at 1216 px no card and no request.
- `picks-settled.test.ts` (pure) and `picks-settled-row.test.tsx`:
  - the link's `href`;
  - no `GET /users/*` request;
  - the Clear name;
  - Clear still works through the page's mutation.
- `share-pick.test.tsx`: the Share link's name, `href` and state on open and
  settled rows, none on void, and clicking it opens the compose dialog over
  the profile.
- `pick-link.test.tsx`:
  - `dataLinkIn` accepts and refuses each form;
  - the address check's accepts and both notes;
  - "Attached pick" and "Remove attached pick";
  - `POST /posts` sends `data_link: {type: "pick", ref_id}` with only its own
    keys;
  - each pick refusal code's message.
- `pick-preview.test.tsx`:
  - each state;
  - the game as text, never a link;
  - "Pick unavailable";
  - a plain repost showing the original's pick preview.

Fixtures: `test/notifications.ts` gains `picksSettledNotification()`,
`test/previews.ts` a pick preview, and `test/my-picks.ts` reuses
FRONTEND-067's.

## Traps

- **Unhandled requests fail tests** (`setupTests.ts:187`). The rail card adds
  two reads to every wide home render. The `*/predictions/*` 404 default
  covers existing tests: check `home-rail.test.tsx` and
  `home-rail-skip.test.tsx` still pass unchanged.
- **The `NotificationOut.type` union** gains `picks_settled` from
  NOTIFICATIONS-003. `describe()`'s default branch stays: an unknown future
  type still renders the generic row (`NotificationRow.tsx:25-30`).
- **`actor_user_id` is non-null** in the schema. Whatever NOTIFICATIONS-003
  stores there for `picks_settled`, the row ignores it.
- **Feed entry budget.** `PickPreview` is in the entry, because the feed is the
  first paint. Keep it small: no date-fns beyond `formatDate`, and no new
  icons.
- **The compose undo history.** The pre-filled pick is attached once per
  context, as stats links are (`AttachmentPicker.tsx:85-96`, the StrictMode
  note). Reuse that path; don't attach in a second effect.
- **Times are ET.** "Locks 7:30 PM ET" comes from `lock_at` through the
  shared helper, never the browser's zone.

## Browser pass

At 360 and 1280 px, light and dark, with the flag on in `backend-dev`, after
`scripts/predictions_run.py settle` (settlement publishes `PicksSettled` in
process in dev, so the row appears):

- the rail card at 1280 (and none at 1216);
- a `picks_settled` row and its link landing on the focused "Your picks";
- Share, then post, then the feed card's preview;
- a void pick's preview;
- the flag off: home, notifications and the feed unchanged;
- axe and forced colours.

## Director follow-ups (restricted trees, Director PR)

- `FrontendUI/layout.md` §3, the `/` row: the rail is the search bar, results,
  "Your picks this week", then Recent games. The `/compose` row: "Attach
  stats" or an attached pick.
- `FrontendUI/components-map-posts.md` §5: `PickPreview` beside the three
  previews, and the `picks_settled` row of `NotificationRow`.
- `FrontendUI/components-map-pages.md` §5: the `routes/HomeView` row (the
  card) and a `features/predictions/PicksThisWeek` row.
- `wiki/GeneralContext/Architecture/business-rules.md` "Notifications": the
  fourth type's wording, if track 40's Director PR didn't already write it.
