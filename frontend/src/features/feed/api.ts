import {
  hashKey,
  type InfiniteData,
  type QueryClient,
  type QueryKey,
} from "@tanstack/react-query";

import { apiClient } from "../../api/client";
import type { components } from "../../api/schema";

/**
 * The endpoints this feature reads and writes, the cache keys their answers
 * live under, and the helpers that edit a cached post in place.
 *
 * Every type here is an alias of the generated schema — nothing in this folder
 * hand-writes an API shape, and all HTTP goes through `api/client.ts`.
 *
 * The keys are built by functions rather than spelled out in four components,
 * for the same reason `features/profile/api.ts` does it: the optimistic patch,
 * the rollback and the invalidation after them have to name the *same* entry by
 * construction rather than by three people spelling it the same way.
 */

export type FeedPageBody = components["schemas"]["FeedPage"];
export type HomeFeedPageBody = components["schemas"]["HomeFeedPage"];
export type HistoryPageBody = components["schemas"]["HistoryPage"];
export type MediaItemView = components["schemas"]["MediaItemView"];
export type PostView = components["schemas"]["PostView"];
export type ThreadView = components["schemas"]["ThreadView"];

/**
 * The prefix every entry this feature caches sits under.
 *
 * A post is not owned by one entry: it is in the page of the feed it arrived
 * on, again in every thread opened on it or on its parent, and inside every
 * repost of it. So the root is what a like cancels, patches and rolls back
 * across — the *exact* keys it then invalidates are the ones that turned out to
 * hold that post, which is narrower than the root and is computed rather than
 * assumed (see `TogglePostAction` in `PostAction.tsx`, and the thread modal's
 * refresh after a reply).
 */
export const FEED_KEY_ROOT = ["feed"] as const;

/**
 * `GET /feed`, the home feed's seeded sequence (ADR 0056), as one infinite query.
 *
 * Every batch of the sequence is one cache entry, not one per cursor: the
 * infinite query keeps the batches in order and remembers the cursor that
 * fetched each.
 *
 * **Nothing reshuffles it** (ADR 0056 item 15). A refetch of an infinite query
 * starts again from its first page, which carries no cursor, and no cursor is a
 * new seed: a reshuffle under the reader's thumb. So the query never goes stale
 * (`staleTime: Infinity` in `FeedPage`, so a remount reads the cache), and
 * every refresh after a like, a repost, a delete, a reply or a new post goes
 * through `refreshFeedCaches`, which passes this entry by while search, threads
 * and profiles are read again. Those actions patch its cached copy instead.
 * The only ways to a new sequence are a reload and `resetHomeFeed`.
 */
export const FEED_PAGES_KEY = ["feed", "pages"] as const;

const HOME_FEED_HASH = hashKey(FEED_PAGES_KEY);

/**
 * Read cached posts again after something changed them: the given entries
 * (exact keys), or with none every entry under `FEED_KEY_ROOT` — and never the
 * home feed's (`FEED_PAGES_KEY`), whose copy the action patched in place. The
 * one place that rule lives.
 */
export function refreshFeedCaches(
  queryClient: QueryClient,
  keys?: readonly QueryKey[],
): void {
  const notHomeFeed = (query: { queryHash: string }): boolean =>
    query.queryHash !== HOME_FEED_HASH;
  if (keys === undefined) {
    void queryClient.invalidateQueries({
      queryKey: FEED_KEY_ROOT,
      predicate: notHomeFeed,
    });
    return;
  }
  for (const queryKey of keys) {
    void queryClient.invalidateQueries({
      queryKey,
      exact: true,
      predicate: notHomeFeed,
    });
  }
}

/** `GET /feed/thread/{post_id}` — one entry per thread opened in the modal. */
export function threadKey(postId: number): readonly ["feed", "thread", number] {
  return ["feed", "thread", postId] as const;
}

/**
 * One batch of the home feed: `GET /feed?cursor=`.
 *
 * The first batch sends no `cursor` at all rather than `cursor=null`: no cursor
 * is what asks for a new sequence. No `limit` either; the server's default is
 * the batch.
 */
export async function fetchHomeFeedPage(
  cursor: string | null,
): Promise<HomeFeedPageBody> {
  const query = cursor === null ? {} : { cursor };
  const { data, response } = await apiClient.GET("/feed", {
    params: { query },
  });
  if (!response.ok || data === undefined) {
    throw new Error(`GET /feed answered ${response.status}`);
  }
  return data;
}

/**
 * Start the home feed's sequence over (ADR 0056 items 8 and 9): its Refresh,
 * and a follow or unfollow, which changes what belongs in it.
 *
 * A reset, not an invalidation: invalidating would refetch every loaded batch,
 * the first with no cursor (a new seed) and the rest under stale cursors. A
 * reset drops the batches, so the one request that follows, if the feed is on
 * screen, is a first batch. Every other entry under the root is left alone.
 */
export function resetHomeFeed(queryClient: QueryClient): Promise<void> {
  return queryClient.resetQueries({ queryKey: FEED_PAGES_KEY, exact: true });
}

/**
 * `GET /feed/thread/{post_id}` — the root plus its **direct** replies only
 * ([[0x06-feed]] Routes). There is no whole-thread read to call: a deeper level
 * is this same request against the reply that carries it.
 *
 * A 404 is `null`, not a failure: the post is unknown, or its author was
 * removed, and that is an answer the thread modal shows ("Post not found")
 * rather than an error it offers to retry. A root its owner deleted is a 200
 * with `root: null` and `root_deleted: true`, its surviving replies kept.
 */
export async function fetchThread(postId: number): Promise<ThreadView | null> {
  const { data, response } = await apiClient.GET("/feed/thread/{post_id}", {
    params: { path: { post_id: postId } },
  });
  if (response.status === 404) return null;
  if (!response.ok || data === undefined) {
    throw new Error(`GET /feed/thread/${postId} answered ${response.status}`);
  }
  return data;
}

/**
 * A like or a repost the server refused because the post is gone: its author
 * deleted it after this page read it. Only a `POST` answering 404 says so; an
 * unlike's 404 can also mean it was not liked.
 */
export class PostRemoved extends Error {
  constructor(message: string) {
    super(message);
    this.name = "PostRemoved";
  }
}

/**
 * Like (`POST`) or unlike (`DELETE`) on the one path. Both answer 204, so there
 * is no body to read and `response.ok` is the whole result.
 */
export async function setLiked(postId: number, liked: boolean): Promise<void> {
  const options = { params: { path: { post_id: postId } } } as const;
  const { response } = liked
    ? await apiClient.POST("/posts/{post_id}/like", options)
    : await apiClient.DELETE("/posts/{post_id}/like", options);

  if (!response.ok) {
    const message = `${liked ? "POST" : "DELETE"} /posts/${postId}/like answered ${response.status}`;
    throw liked && response.status === 404
      ? new PostRemoved(message)
      : new Error(message);
  }
}

/**
 * A repost the server refused for posting too quickly (`POSTS-002`), which the
 * card says differently from any other failure (`FRONTEND-026`).
 */
export class RepostRateLimited extends Error {
  constructor(message: string) {
    super(message);
    this.name = "RepostRateLimited";
  }
}

/**
 * Repost (`POST`) or undo it (`DELETE`) on the one path — the twin of
 * `setLiked`. `POST` answers 201 with the new repost, or 200 with the one the
 * viewer already had; `DELETE` answers 204. The body is not read: what the card
 * shows is the original's `reposted_by_viewer` and `repost_count`, which the
 * refetch after the toggle brings back. Any other status (a 409 for a repost
 * that has replies of its own, say) is a failure the card rolls back.
 *
 * Only a `POST` answering 429 is `RepostRateLimited`: an undo is not posting,
 * and can only see a 429 from the edge.
 */
export async function setReposted(
  postId: number,
  reposted: boolean,
): Promise<void> {
  const options = { params: { path: { post_id: postId } } } as const;
  const { response } = reposted
    ? await apiClient.POST("/posts/{post_id}/repost", options)
    : await apiClient.DELETE("/posts/{post_id}/repost", options);

  if (!response.ok) {
    const message = `${reposted ? "POST" : "DELETE"} /posts/${postId}/repost answered ${response.status}`;
    if (reposted && response.status === 429)
      throw new RepostRateLimited(message);
    if (reposted && response.status === 404) throw new PostRemoved(message);
    throw new Error(message);
  }
}

/**
 * A post-lifecycle request the server refused, with the status it answered:
 * the menu's confirms say what happened from it (`FRONTEND-012`).
 */
export class PostRequestError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "PostRequestError";
  }
}

/**
 * `POST /posts/{post_id}/report` → 204 (the `reported` flag, [[0x03d-posts-reports]] Report).
 * Idempotent on the server: a second report by the same viewer is another
 * 204, and nothing in `PostView` says it was ever sent.
 */
export async function reportPost(postId: number): Promise<void> {
  const { response } = await apiClient.POST("/posts/{post_id}/report", {
    params: { path: { post_id: postId } },
  });
  if (!response.ok) {
    throw new PostRequestError(
      `POST /posts/${postId}/report answered ${response.status}`,
      response.status,
    );
  }
}

/**
 * `DELETE /posts/{post_id}` → 204, the owner's soft delete (`POSTS-004`): 204
 * again on a repeat, 403 for someone else's post, 404 for an unknown one, 409
 * for a plain repost (which `setReposted(…, false)` on its original removes).
 */
export async function deletePost(postId: number): Promise<void> {
  const { response } = await apiClient.DELETE("/posts/{post_id}", {
    params: { path: { post_id: postId } },
  });
  if (!response.ok) {
    throw new PostRequestError(
      `DELETE /posts/${postId} answered ${response.status}`,
      response.status,
    );
  }
}

/**
 * The two cached shapes that can contain a post: a run of feed pages, and one
 * thread. Both are walked by the same two helpers below so that an optimistic
 * edit reaches every rendering of a post rather than only the one that was
 * clicked — the same post is on screen twice the moment a thread is opened on
 * a post the feed also lists. A thread read that answered 404 is cached as
 * `null`, which holds no post.
 *
 * **A repost carries a further copy** (UI-009): its `reposted_post` is the
 * original's own view, one level deep. A plain repost renders that copy as the
 * original's card, so both helpers look inside it too; otherwise liking an
 * original through a repost of it would leave the original's own card behind.
 */
export type FeedCacheValue =
  | InfiniteData<
      FeedPageBody | HomeFeedPageBody | HistoryPageBody,
      number | string | null
    >
  | ThreadView
  | null;

/** Whether this post is `postId`, or reposts it. */
function holds(post: PostView, postId: number): boolean {
  return post.id === postId || post.reposted_post?.id === postId;
}

/** Whether this cached value has the post in it at all, a repost's original included. */
export function cacheHolds(
  value: FeedCacheValue | undefined,
  postId: number,
): boolean {
  if (value === undefined || value === null) return false;
  if ("pages" in value) {
    return value.pages.some((page) =>
      page.items.some((post) => holds(post, postId)),
    );
  }
  return (
    (value.root !== null && holds(value.root, postId)) ||
    value.replies.some((post) => holds(post, postId))
  );
}

/**
 * The same cached value with `update` applied to every post in it, and to the
 * `reposted_post` inside each repost (left `null` when the original is gone).
 *
 * Copies rather than edits: react-query hands observers the object it holds, and
 * a component that was given the same reference back re-renders into the old
 * numbers no matter what was written into it.
 */
export function mapCachedPosts(
  value: FeedCacheValue | undefined,
  update: (post: PostView) => PostView,
): FeedCacheValue | undefined {
  if (value === undefined || value === null) return value;
  const deep = (post: PostView): PostView => {
    const updated = update(post);
    return updated.reposted_post === null
      ? updated
      : { ...updated, reposted_post: update(updated.reposted_post) };
  };
  if ("pages" in value) {
    return {
      ...value,
      pages: value.pages.map((page) => ({
        ...page,
        items: page.items.map(deep),
      })),
    };
  }
  return {
    ...value,
    root: value.root === null ? null : deep(value.root),
    replies: value.replies.map(deep),
  };
}

/**
 * The same cached value with a deleted post taken out of it (`FRONTEND-012`),
 * as the server will answer it once read again ([[0x03b-posts-actions]] "Post
 * deletion"): gone from a page of the feed, search or a profile; a thread's
 * root replaced by the removed-post card with its replies kept; gone from
 * a thread's replies; and inside any repost of it, the original replaced by
 * `reposted_post_deleted`, which the card shows as removed.
 */
export function withoutPost(
  value: FeedCacheValue | undefined,
  postId: number,
): FeedCacheValue | undefined {
  if (value === undefined || value === null) return value;
  const keep = (post: PostView): boolean => post.id !== postId;
  const orphan = (post: PostView): PostView =>
    post.reposted_post?.id === postId
      ? { ...post, reposted_post: null, reposted_post_deleted: true }
      : post;
  if ("pages" in value) {
    return {
      ...value,
      pages: value.pages.map((page) => ({
        ...page,
        items: page.items.filter(keep).map(orphan),
      })),
    };
  }
  const rootGone = value.root !== null && value.root.id === postId;
  return {
    ...value,
    root: value.root === null || rootGone ? null : orphan(value.root),
    root_deleted: value.root_deleted || rootGone,
    replies: value.replies.filter(keep).map(orphan),
  };
}

/**
 * A post as it looks the instant the viewer likes or unlikes it.
 *
 * The count moves with the control, because those are the two things a reader
 * watches. It is floored at zero for the case the guess is wrong in the
 * unlikely direction — the server decides the real number, and `onSettled`
 * asks it.
 */
export function withLike(post: PostView, liked: boolean): PostView {
  return {
    ...post,
    liked_by_viewer: liked,
    like_count: Math.max(0, post.like_count + (liked ? 1 : -1)),
  };
}

/**
 * A post as it looks the instant the viewer reposts it or undoes the repost —
 * `withLike`'s twin, floored at zero for the same reason.
 */
export function withRepost(post: PostView, reposted: boolean): PostView {
  return {
    ...post,
    reposted_by_viewer: reposted,
    repost_count: Math.max(0, post.repost_count + (reposted ? 1 : -1)),
  };
}

/**
 * A post with one reply more (`delta` 1) or fewer (`delta` -1), floored at
 * zero. For the copies nothing will read again — the home feed's, which is
 * never refetched (`FEED_PAGES_KEY`) — so a reply posted or deleted under a
 * card still moves the count the card shows.
 */
export function withReplyCount(post: PostView, delta: 1 | -1): PostView {
  return { ...post, reply_count: Math.max(0, post.reply_count + delta) };
}

/**
 * A repost with nothing of its own to say stands for the original. A repost
 * with text or media is a quote, and a post in its own right. Here rather than
 * in `PostNode`, because what a card shows is also what `useCardReady` waits
 * for (`FRONTEND-015`).
 */
export function isPlainRepost(post: PostView): boolean {
  return (
    post.is_repost &&
    (post.text === null || post.text === "") &&
    post.media.length === 0
  );
}

/**
 * The public-media join lives in `lib/mediaUrl.ts`, shared with compose and
 * `Avatar`; the feed's components and tests read it from here.
 */
export { mediaUrl } from "../../lib/mediaUrl";
