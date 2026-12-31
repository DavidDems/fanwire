---
type: reference
---

# 0x08f — Frontend: feed

**Agent-facing.** Part of [[0x08-frontend]] (index, cross-cutting contracts).

## Feed and threads (`FRONTEND-005`)

`src/features/feed/`, wired at `/` and **public** — the guest feed is a read path
by decision ([[0x06-feed]] Security), and a guard on `/` is a regression.

- **`PinnedPostDecorator` is deliberately not built, and this is the record of
  why.** [[wiki/CodeContext/Standards/gof-patterns|GoF patterns]] names it
  alongside `LiveScoreTickerDecorator` (itself removed by `EVENTS-003`, below),
  so the next reader of that document will reasonably ask where it went. **No backend field marks a post as pinned** —
  [[0x03a-posts-post]] has no such column — so it would decorate a condition that
  cannot occur. YAGNI, and the acceptance criterion is written as an absence
  precisely so a test can pin it: `feed-isolation.test.ts` sweeps the whole of
  `src/` for the name, and assembles that name from fragments so the sweep does
  not match the file performing it. **Do not re-add it** without a column that
  makes it mean something.
- **One request, and the UI never learns which ranking it got.** A guest and a
  signed-in visitor both issue the same `GET /feed`; the backend deals both the
  same seeded sequence, with a followed lane only a viewer has ([[0x06-feed]]
  "Home feed sequence").
  An `if (isSignedIn) renderPersonalized()` duplicates a decision the backend
  already made and drifts the moment the ranking changes. This is pinned twice,
  because neither half is sufficient: behaviourally, the same response is
  rendered to both visitors and compared whole; and structurally, from disk,
  because a branch that happens to agree for a fixture passes every behavioural
  assertion. The structural half bans the *vocabulary* of that decision from the
  unit's code, with comments stripped first — a good implementation should stay
  free to explain that the backend chose. It is a lexical proxy for the
  property, not the property: a branch spelled `if (session)` is caught only by
  the behavioural half.
- **The home feed pages by the server's cursor (`FRONTEND-084`, ADR 0056).**
  `fetchHomeFeedPage` sends no cursor for the first batch (a new sequence) and
  no `limit` (the server's batch of 4); `getNextPageParam` returns
  `next_cursor`, and only a `null` one ends it, never a short or empty batch.
  Posts render once, at their first occurrence across batches (the sequence
  may deal one again). A batch with `reset` (the follow set changed elsewhere)
  replaces every batch before it, in the query's `select`, so the cached
  cursors stay as the server sent them.
- **The end card.** `end` is `exhausted` ("You're all caught up") or `capped`
  ("Refresh for a new mix"): an `EmptyState` with a Refresh button. An empty
  pool is the same card. Refresh moves focus to the feed's heading, which
  scrolls the window to the top, then calls `resetHomeFeed`
  (`resetQueries`): otherwise the new sequence's sentinel would be in view at
  once and load batch after batch.
- **The next batch loads on scroll**, through an `IntersectionObserver`
  sentinel after the last card, mounted while there is a next batch, none is
  in flight and the last one did not fail; Load more stays as the keyboard and
  fallback path. `setupTests.ts` installs a recording stub
  (`src/test/intersection-observer.ts`) for every test; nothing intersects
  until a test says so.
- **The mix stays put (ADR 0056 item 15).** The home query is never stale, so
  a remount reads the cache, and `refreshFeedCaches` (the one refresh after a
  like, repost, delete, reply or new post) invalidates threads, search and
  profiles but passes the home feed by: a refetch would start with a
  cursor-less batch, a new mix. Only a page load, Refresh and a follow change
  start one. `FollowButton` calls `resetHomeFeed` when a follow or unfollow
  settles, on success and on rollback (`resetQueries`: invalidating an
  infinite query refetches its pages). The composer still closes over the page
  it opened on; a new post is found on the author's profile, and joins a
  sequence only after Refresh.
- **Feed pages are not keyed by cursor.** `["feed", "pages"]` is the whole
  infinite query; `["feed", "thread", <postId>]` is one thread, as the modal
  reads it (a 404 is cached as `null`, `FRONTEND-010`). A key
  carrying the cursor would make page two an entry that page one could never
  extend.
- **The optimistic like's snapshot is not in the button.** A post is not owned by
  one cache entry: it is in whichever feed page it arrived on, in every open
  thread that shows it, in search results, and since `UI-009` inside
  every repost of it (`reposted_post`), so state beside the cache moves one
  copy and leaves another stale **on the same screen**. `onMutate` patches every
  entry under `["feed"]` that actually holds the post, and that filtered list of
  entries *is* the rollback context — which is how `onSettled` can still
  invalidate **exact** keys, computed from the patch rather than assumed. The
  count moves with the control, and both are restored on failure; those are the
  two things a user sees change.
- **Every post renders through one `PostNode`, including at depth.** A thread is
  replies, and replies are posts ([[wiki/CodeContext/Standards/gof-patterns|GoF patterns]] Composite). The card
  renders from its `post` **prop** and the thread query supplies only the
  replies — a node that preferred the thread response's own `root` would render
  a post from a different cache entry than its parent is rendering from.
  **Since `FRONTEND-010` there is no inline thread**: no `Show replies`
  disclosure and no `nested` prop. Replies are read only by the thread modal
  ([[0x08g-frontend-thread]]), where each is again a `PostNode` card.
- **`GET /feed/thread/{id}` is one level per request.** It returns the root
  plus **direct** replies only; a deeper level is the same request on the
  reply, which the modal makes when a reply's own thread is opened. The
  endpoint does not offer a whole thread and the shape exists to stop a client
  trying.
- **A media item that cannot be shown keeps its frame** (since `FRONTEND-015`,
  which replaced "leaves nothing behind": a dropped picture is a layout
  shift). An error, a `null` `s3_key_public` or the card's timeout renders no
  `<img>`, and the frame holds a neutral "Image unavailable" line instead.
  Media renders from `s3_key_public` (the served image), not
  `s3_key_thumbnail` — the composer's widget uses the thumbnail, and these are
  different jobs.
- **Reply is an address, never an import**: since `FRONTEND-010`,
  `/posts/<id>?reply=1`, the thread modal with its composer focused. The feed
  never imports `features/compose` or `features/thread`; a route is the one
  seam a feature folder can offer another ([[0x00-architecture]] Connection
  rule), enforced from disk along with a ban on importing any sibling feature.
  `/compose?reply_to=<id>` and `?repost_of=<id>` still work for anyone who
  opens them; nothing on the card links there any more.
- **A thread with no replies says "No replies yet."** (`UI-005`, kept by
  the modal). An `EmptyState`, shown only once the thread read has answered.
- **No live-score ticker since `EVENTS-003` (2026-10-13).** `PostView` lost
  `live_scores` when the API-SPORTS path was retired ([[0x06-feed]]), so
  `LiveScoreTickerDecorator` and its styles are gone and `PostNode` renders its
  view directly. `GameScore`, whose `compact` variant only the ticker used, was
  left with no caller and deleted (`FRONTEND-058`).

### A shared pick's preview (`FRONTEND-068`)

`LinkPreview` routes a `pick` to `previews/PickPreview`: the kicker "Pick", "BOS at MIA" with a small `TeamIcon` each and the date, "Picked Boston Celtics · +14", and the state in `lib/pickState.ts`'s words ("Won +14", "Lost", "Postponed, not counted"). An open pick shows no state word: the preview carries no lock time. The game is plain text (the preview has no `games.id`, ADR 0049 item 7), and a pick whose preview is null reads "Pick unavailable".

### The stats previews, one link a box (`FRONTEND-078`)

- **Three figures (F24).** A player-game preview shows PTS, REB and AST (a DNP keeps its "Did not play" line); a player-career preview shows the same three per game, its kicker and seasons · games line unchanged. Minutes and shooting are on the player page, not the card.
- **A game preview is its score line.** The kicker, both teams with icons and scores, and "Final · <winner> won · <date>". The period table (`PeriodScores`) is deleted; the API still sends the line scores, and the game page's `LineScore` shows them.
- **The box is the link.** `.preview` is `position: relative` and the headline link's `::after` covers it (`inset: 0`), so the whole box is one hit area and one tab stop, its target and link state unchanged. The headline is body text, semibold, never underlined. A linked box on hover, or while its link shows keyboard focus (`:has(a:focus-visible)`), takes `--color-border-strong` and `--color-surface`, which reads apart from a hovered card's muted fill; a pick (no link) has no hover state. Not `:focus-within`: closing a detail returns focus to the link, which kept the box lit after a mouse click. The trade-off: a preview's text cannot be drag-selected.

### The card's hover (`FRONTEND-078`, F25)

A card's surface opens its thread, so `.post` and the quoted box show `cursor: pointer` and a `--color-surface-muted` fill on hover; the quoted box also takes `--color-border-strong`. No link colour sits on that fill (`accessibility.md`): inside a hovered card the game mentions, the author and reposter names and Show this thread take `--color-text`, keeping their underline or weight. Hover never underlines the timestamp, Show this thread or the reply count (ADR 0052 note A). The card gains no `tabindex`; the timestamp stays the keyboard path.

### The post card (`UI-009`)

- **One control shape, `PostAction`.** Like, reply and repost are each an
  icon-only ghost `sm` control (the hit area stays above 24 × 24) followed by
  its count as text: "0 likes", "1 like", "1,000 replies". `countText`
  (`counts.ts`) formats the number with `Intl.NumberFormat` and picks the
  noun by hand, singular at exactly one. The count is outside the control and
  never in its name, so a stranger's like does not rename the button.
- **Fixed names, `aria-pressed` for state (the human, 2026-10-16).** The
  buttons are always "Like" and "Repost" (the `aria-label`); the viewer's
  state is `aria-pressed`, and a pressed control swaps to `HeartFilledIcon`
  or the heavier `Repeat2FilledIcon`, so the state is not colour alone.
  Reply is a link named "Reply", with no pressed state. This supersedes the
  task's "Unlike"/"Undo repost" wording and `components.md` §2's "not
  `aria-pressed`" for these two controls: a name that changes *and* a pressed
  state is the same fact said twice.
- **One optimistic pattern, `TogglePostAction`.** Like and repost differ only
  in the request (`setLiked`, `setReposted`) and the edit (`withLike`,
  `withRepost`); the cancel, the snapshot of every entry that holds the post,
  the patch, the rollback with an `InlineAlert`, the exact-key invalidation
  and the sign-in redirect for a guest are written once. The control is
  disabled while its request is in flight. `cacheHolds` and `mapCachedPosts`
  also look inside a post's `reposted_post`, so liking an original through a
  repost card moves the original's own card in the same render.
- **A reply moves the reply count in place.** Once a reply is posted, the
  thread modal raises the parent's `reply_count` in every cached copy
  (`withReplyCount`), and a delete lowers its parent's; the other caches are
  then refreshed through `refreshFeedCaches`, the home feed patched only.
- **A plain repost is the original.** Plain means `is_repost` with no text
  and no media, the same rule as [[0x03b-posts-actions]] "The repost toggle". It
  renders as a line "↻ <name> reposted" (the name links to the reposter's
  profile), then the original's content, controls and counts, all acting
  on `reposted_post.id`, and opening the original's thread. A null `reposted_post` reads "This post is
  unavailable". Still one `PostNode`: the node picks its subject, the post or
  its original, and renders that.
- **A quote repost is its own post** with the original inside as a compact
  bordered box (author, time, text clamped to three lines, no controls).
  Its time links to `/posts/<original id>` and a click inside the box opens
  the original's thread (`FRONTEND-010`); the author still links to their
  profile. A null original there reads "This post is unavailable".
  **A plain repost of a quote shows no box**: `reposted_post` is one level
  deep ([[0x06-feed]]), so the quote inside always arrives with its own
  `reposted_post` null, which is the depth cut, not a missing original.
- **A reply shows what it answers (`FRONTEND-034`).** A reply's card is the
  reply at full size, then its `replied_post` in the quote's box (plus a `sm`
  avatar, text clamped to four lines, no controls or media; a click in it
  opens the parent's thread), then the reply's own action row, then a "Show
  this thread" link to `/posts/<parent_post_id>` with the flow's state. A
  null parent is the quote's muted `POST_REMOVED_MESSAGE` or "This post is
  unavailable" box, and Show this thread stays. A decorative 2 px
  `--color-border` line (`.threaded::before`, a border so forced colours keep
  it) runs in the left gutter from under the avatar to that link. It applies
  to the subject, so a plain repost of a reply has the box and a quote of a
  reply does not. `PostNode`/`PreparedPostNode` take `showParent` (default
  true); the thread modal's Replies list passes `false`, its parent being the
  card above.
