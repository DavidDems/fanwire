---
type: decision
---

# 0056 - The home feed is a seeded weighted-random sequence

Decision: 2026-12-18. The human (items 1–10) described the algorithm and answered four questions (items 3, 4, 6, 9). Items 11–15 are Director defaults the human may still change. **Replaces** the chronological home feed of [0x06-feed](../../CodeContext/Modules/0x06-feed.md) "Ranking strategy" (`FollowsAndPreferredTeamStrategy`, `GuestRecentStrategy`). Profiles (`GET /feed/user/{id}`), history, thread and search stay as they are. The business rule stands: a feed algorithm, drawn from likes and follows and the preferred team, a guest feed, simple ([business-rules](../Architecture/business-rules.md) "Feed").

## Context

A signed-in viewer's feed is `followed + self` only (`strategies.py`). Right after following someone with no posts it shows nothing, and after following one person it shows only them. The human wants a feed that feels like a normal randomized one: refresh or scroll for something else, popular posts likelier, followed authors favoured, never empty while any post exists. The same sequence serves guests.

## Choice

1. **One pool, two lanes.** The pool is every visible post (the existing `query_feed_posts` visibility and reply-needs-a-like rules). Lane **followed** is posts by the viewer's active followed ids and the viewer; lane **other** is the rest. A guest, or a viewer who follows nobody, has only the other lane.
2. **Weighted random without replacement, from a seed.** Each post gets weight `w`, and a key `-ln(u) / w` where `u` in (0,1) is a hash of `(seed, post id)`. A lane is read in ascending key order. The order is a pure function of `(seed, data)`, so continuity needs **no server state and no list of seen posts**; the cursor carries what is needed to continue. (This is the exponential-clock form of weighted sampling: the next post is chosen with probability proportional to `w`.)
3. **A fixed slot pattern gives the 2/3** (the human's choice). Of every three positions in the sequence, two come from the followed lane and one from the other, by global position, so no batch of 4 lacks followed posts and the share is exact. A lane that runs dry is refilled from the other, so the feed is empty only when the pool is. This closes the bug.
4. **Recency is in the weight** (the human's choice). `w = (1 + ln(1+likes) + 1.5·ln(1+replies) + 1.5·ln(1+reposts)) × recency`, with `recency = max(0.1, 0.5^(age_hours / 72))` and a ×1.5 boost under 24 hours. Logs stop a viral post owning the feed; age keeps game-night posts on top and gives a new author's post a chance. All constants live in one module, tuned by the unit, not here. Counts exclude soft-deleted authors, as `like_counts` and the other batch counts do.
5. **The preferred team is a mild multiplier** (×1.5) on posts linked to its games, in both lanes, replacing today's team filter.
6. **Batches of 4** by default (the human), `limit` still 1–50. Page size is a free parameter of the sequence, so the first request may ask for more.
7. **The cursor is opaque and unsigned.** It holds the seed, the position, each lane's last key, and a hash of the viewer's followed ids. A request with no cursor mints a new seed (so a page load or refresh is a new sequence); a malformed cursor or an out-of-range position is 422. Nothing in it is a secret, and a forged one only chooses a shuffle.
8. **Follow or unfollow resets the feed, in two places.** The server compares the cursor's followed-set hash with the current one and, on a mismatch (a follow in another tab or on another device), answers with a fresh first page marked `reset`. The frontend also **resets** the feed query on follow and unfollow: `resetQueries`, not `invalidateQueries`, because invalidating an infinite query refetches every loaded page with its old cursor.
9. **The sequence ends two ways, and the user sees both** (the human's choice for the cap): the pool runs out ("You're all caught up") or the length cap is reached, **100 posts (25 batches)**, default ("Refresh for a new mix"). Both show an end card with a Refresh button that mints a new seed; there is no silent jump to the top. The response says which end it is.
10. **No stored post count** (the human's choice). The pool is read by the feed query, so a counter would only drift against soft-deletes, deactivated authors and the reply rule, and `feed/` owns no table. Per-post like, reply and repost counters, and any total, wait until the pool passes about 50,000 posts; until then the weights come from grouped counts in the query. A seen-posts marker is the same kind of later item ("thousands of posts", the human).
11. **The pool query lives in `posts/`**, as a new public read next to `query_feed_posts` (the connection rule); `feed/` supplies the followed ids, the weights module and the seed.
12. **Repeats are expected and tolerated.** A like landing mid-session changes a key, so a post may repeat or be skipped across pages. The frontend drops an id it already shows and treats only a null cursor as the end, never a short page.
13. **Scroll loads the next batch**, with an `IntersectionObserver` sentinel (the test environment gets a stub in `setupTests.ts`, in scope for a hand-run unit); the "Load more" button stays as the keyboard and fallback path.
14. **A plain repost** weighs by the original's counts (its own are always zero). Whether an original and its repost may both appear in one sequence is the unit's call; the default is to allow it.
15. **A new post** by the viewer does not pin to the top, and the sequence only resets with a refresh. The unit checks where the composer sends the author after posting, so they are not left looking for their post.

## Consequences

- A post's chance rises with engagement and falls with age, so the home feed is no longer newest-first; the chronological view lives on profiles.
- One cost to watch: each page scans the pool to compute keys. That is cheap to a few tens of thousands of posts, and the 100-post cap bounds the pages a user can ask for. Past that, a candidate cap (recent and popular) or stored counters is the next step; both are new ADRs.
- A like or repost can reorder what a user has not yet scrolled to; only a repeat is visible, and it is dropped client-side.
- `FeedPage`'s `next_before_id` stays for profiles; the home feed gets its own page shape with a cursor and the end reason.
