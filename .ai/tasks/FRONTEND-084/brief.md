# FRONTEND-084: the home feed on the weighted-random sequence

Prose for the Manager. Nothing parses this file; the contract is `task.json`.

## Why

ADR 0056. FEED-004 replaces `GET /feed`'s chronological `before_id` paging with a seeded sequence and an opaque cursor. The home feed has to page by that cursor, show where the sequence ends, load as the reader scrolls, and start over when the follow set changes. Nothing else may start it over: a reshuffle under the reader's thumb is the bug this avoids.

## Shared contract (FEED-004 and FRONTEND-084)

`GET /feed?cursor=&limit=`, default `limit` 4. Response `HomeFeedPage`:

| Field | Type | Meaning |
|---|---|---|
| `items` | `PostView[]` | This batch, in sequence order. |
| `next_cursor` | `string \| null` | Opaque. Null exactly when `end` is set. |
| `end` | `"exhausted" \| "capped" \| null` | The pool ran out, or the 100-post cap was reached. |
| `reset` | `bool` | The server restarted the sequence: the cursor's followed set no longer matched. |

No cursor means a new seed. Profiles keep `FeedPage { items, next_before_id }` on `GET /feed/user/{id}`.

## Notes

- **Branching.** Cut `agent/FRONTEND-084` from `outstanding-track-54` after FEED-004 merges there. The PR targets that branch. The two units land on `main` together. Brief 55's FRONTEND-086 edits `FeedPage` after that landing.
- **`resetQueries`, not `invalidateQueries`.** Invalidating an infinite query refetches the loaded pages. The first refetch carries no cursor, so it mints a new seed, and the later pages follow from it or from stale cursors. Either way the reader's feed changes.
- **What reshuffles today.** `PostAction.tsx` invalidates the exact keys holding a post, `FEED_PAGES_KEY` included. `PostMenu.tsx` does the same after a delete. `ThreadModal.tsx` refreshes after a reply. `ComposePage.tsx` invalidates the whole `["feed"]` prefix. The app's `staleTime` of 30 s refetches on remount. Each of these must leave the home feed's order alone. Two ways to do it: patch the cache and skip the home feed's refetch, or give that query `staleTime: Infinity` and exclude it from invalidation. Pick one, keep it in one place, and keep search, threads and profiles refreshing as they do now.
- **The composer (item 15).** A new post does not appear at the top of a sequence. Check where `ComposePage` sends the author after posting, and make sure they can find the post: their profile, or the thread. Record the choice in the PR and in 0x08f.
- **`FollowButton` lives in `features/profile/`.** If an isolation test forbids importing `features/feed/`, export the key, or a `resetHomeFeed(queryClient)` helper, from a module both may import, rather than spelling the key twice.
- **IntersectionObserver.** jsdom has none. A stub that records observers, plus a helper a test calls to fire an intersection, belongs in `src/test/`, installed by `setupTests.ts` only when absent. Without that stub every existing test that renders the feed breaks once the sentinel exists. The test commit may import the helper directly. `setupTests.ts` is code-agent territory, so the global install lands with the implementation.
- **Dedupe.** Do it at render, by id, across pages, and keep the first occurrence. A batch that is all repeats must still let the sentinel fire again.
- **Test fixtures.** `src/test/feed.ts`'s `feedPage()`/`feedStub()` build the old shape and stay for profiles. Add home-feed builders beside them, and move every home-feed mock in `App.test.tsx`, `auth/*.test.tsx` and `routes/*.test.tsx` to the new shape.
- **Parallel containers flake `frontend-test`.** Rerun it alone before calling a failure real.
