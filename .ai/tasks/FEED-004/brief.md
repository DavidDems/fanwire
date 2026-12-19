# FEED-004: the weighted-random home feed sequence

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0056. Today a signed-in viewer's home feed is `followed + self`, newest first (`app/feed/strategies.py`), so following one account with no posts leaves the feed empty. The human wants a feed that feels like a normal shuffled one: followed authors favoured two to one, popular and recent posts likelier, never empty while a post exists, and a fresh mix on refresh. Guests use the same sequence with one lane.

## Shared contract (FEED-004 and FRONTEND-084)

`GET /feed?cursor=&limit=` through `get_optional_current_user`. `limit` defaults to 4, 1 to 50. The response is `HomeFeedPage`:

| Field | Type | Meaning |
|---|---|---|
| `items` | `PostView[]` | This batch, in sequence order. |
| `next_cursor` | `string \| null` | Opaque. Null exactly when `end` is set. |
| `end` | `"exhausted" \| "capped" \| null` | The pool ran out, or the 100-post cap was reached. |
| `reset` | `bool` | The cursor's followed set no longer matched, so this is a fresh first page under a new seed. |

No cursor mints a new seed. A malformed cursor, or a position below 0 or at or past 100, is 422. `FeedPage { items, next_before_id }` stays as the profile route's shape. `PostView` is unchanged, `data_link_preview` included: brief 55's FEED-005 removes it from this route later.

## Notes

- **Branching.** `agent/FEED-004` is cut from `outstanding-track-54` and its PR targets it, not `main`. The regenerated `schema.d.ts` (required by CI's `openapi-drift`) breaks `frontend-typecheck` until FRONTEND-084 adapts the feed page. The two units land on `main` together through the integration branch. Brief 55's FEED-005 starts after that landing.
- **The sequence.** Lane of position `p`: other when `p % 3 == 2`, else followed. A dry lane refills from the other. The cursor carries `p`, so batches stay seamless at any `limit`. Clip a page at position 100.
- **Keys in SQL.** Design note from the brief: `-ln((abs(hashtextextended(seed || ':' || id, 0))::float8 + 1) / 9.3e18) / w`. Cast to `float8` before `abs`: `abs()` of the minimum `bigint` overflows. Pin the function and test it against fixed numbers, because Python must not compute it differently. Carry the last key as text and compare `(key, id)` in SQL.
- **Counts in the pool read.** Start with correlated or grouped counts (likes, direct replies, plain and quote reposts), all leaving out soft-deleted authors as the existing batch counts do. A plain repost takes its original's counts. Measure one page on 5,000 seeded posts and record it in the PR. Don't add a counter column: ADR 0056 item 10 defers that to about 50,000 posts.
- **Where the tests go.** The pool read's own tests go in `backend/tests/posts/test_feed_pool.py`, a new file the spec names (a named path that never exists dangles in `docs graph --check`). The sequence, cursor and route tests go in `backend/tests/feed/`.
- **Connection rule.** `posts/` must not import `feed/`. Pass the weight constants (or a small typed parameter object defined on the `posts/` side) into the new read. The constants themselves live in one `feed/` module.
- **Followed-set hash.** Hash the sorted active followed ids plus the viewer id. A guest hashes to a fixed value. A mismatch answers 200 with `reset` true, never 409.
- **Repeats.** A like landing mid-session changes a key, so a post can repeat across pages. That is accepted (item 12); the client drops duplicates. An original and its plain repost may both appear (item 14 default).
- **The cursor is user input on a public route** (security-abuse-review). Decode defensively: base64url JSON with a fixed field set, integer bounds, a key string that parses as a finite float. Any failure is 422. Nothing in it is secret; a forged one only chooses a shuffle.
- **Existing tests.** `test_strategies.py` goes with the strategies. Tests elsewhere that read `GET /feed` with the old default of 20 posts or compare a signed-in feed to a guest's (`tests/users/test_account_deactivation.py` compares two responses, which now carry different seeds) are rewritten in the test commit to the new contract: pass `limit=50`, compare post-id sets, or reuse one cursor.
- **Not here.** The `TODO/02-backlog.md` "Home feed" row and `Standards/gof-patterns.md`'s `FeedRankingStrategy` lines are Director edits for the track's closing PR.
