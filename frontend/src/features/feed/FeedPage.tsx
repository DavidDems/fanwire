import {
  useInfiniteQuery,
  useQueryClient,
  type InfiniteData,
} from "@tanstack/react-query";
import { useCallback, useEffect, useReducer, useRef } from "react";

import { Button } from "../../components/ui/Button";
import { EmptyState } from "../../components/ui/EmptyState";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { Skeleton } from "../../components/ui/Skeleton";
import { StatusLine } from "../../components/ui/StatusLine";
import styles from "./FeedPage.module.css";
import { PreparedPostNode } from "./PreparedPostNode";
import {
  FEED_PAGES_KEY,
  fetchHomeFeedPage,
  resetHomeFeed,
  type HomeFeedPageBody,
  type PostView,
} from "./api";

/** Three post-shaped placeholders: enough to read as a feed arriving, not a count. */
const SKELETONS = [0, 1, 2] as const;

type HomeFeedData = InfiniteData<HomeFeedPageBody, string | null>;

/** What the end card says, for each way the sequence ends (ADR 0056 item 9). */
const END_MESSAGES: Record<NonNullable<HomeFeedPageBody["end"]>, string> = {
  exhausted: "You’re all caught up",
  capped: "Refresh for a new mix",
};

/**
 * The batches since the server last started the sequence over (ADR 0056 item
 * 8): a `reset` batch is a fresh first batch under a new seed, so whatever was
 * loaded before it is no longer part of the sequence. Dropped here rather than
 * in the cache, so the cursors react-query keeps stay as the server sent them.
 */
function sinceLastReset(data: HomeFeedData): HomeFeedData {
  let start = data.pages.length - 1;
  while (start > 0 && !data.pages[start].reset) start -= 1;
  if (start === 0) return data;
  return {
    pages: data.pages.slice(start),
    pageParams: data.pageParams.slice(start),
  };
}

/**
 * Each post once, at its first occurrence (ADR 0056 item 12): the sequence may
 * deal a post again in a later batch, or twice in one.
 */
function firstOccurrences(pages: readonly HomeFeedPageBody[]): PostView[] {
  const seen = new Set<number>();
  const posts: PostView[] = [];
  for (const page of pages) {
    for (const post of page.items) {
      if (seen.has(post.id)) continue;
      seen.add(post.id);
      posts.push(post);
    }
  }
  return posts;
}

/**
 * The scroll trigger (ADR 0056 item 13): an empty element after the last card
 * that asks for the next batch when it comes into view. Mounted only while
 * there is a next batch, none is in flight and the last one did not fail, so a
 * fresh one is observed after every batch — a batch of nothing but repeats
 * still lets the next one load.
 */
function ScrollSentinel({ onReach }: { onReach: () => void }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const element = ref.current;
    if (element === null) return;
    const observer = new IntersectionObserver((entries) => {
      if (entries.some((entry) => entry.isIntersecting)) onReach();
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [onReach]);
  return <div ref={ref} aria-hidden="true" />;
}

/** Which of the first page's cards are being prepared, until none ever is again. */
interface FirstScreen {
  preparing: ReadonlySet<number>;
  /** The first screen's cards have all been prepared: never busy again. */
  done: boolean;
}

function firstScreen(
  state: FirstScreen,
  [postId, preparing]: [number, boolean],
): FirstScreen {
  if (state.done || preparing === state.preparing.has(postId)) return state;
  const next = new Set(state.preparing);
  if (preparing) next.add(postId);
  else next.delete(postId);
  return { preparing: next, done: next.size === 0 };
}

/**
 * `/` — the home feed: ADR 0056's seeded sequence, a batch at a time.
 *
 * **One request, whoever is asking.** A visitor with no session and a signed-in
 * member issue the same `GET /feed`; the backend decides what belongs in it and
 * this page renders what came back ([[0x06-feed]]). There is deliberately no
 * branch here on who the reader is. `feed-isolation.test.ts` holds this file to
 * that from disk.
 *
 * **Paging is by the server's cursor, not a count.** The first batch carries no
 * cursor (a new sequence); each next batch carries the previous batch's
 * `next_cursor`, and only a `null` one ends it. A short or empty batch is not an
 * end: view assembly can drop a post, and a batch of repeats renders nothing.
 * A post already shown is not rendered again; a `reset` batch replaces every
 * batch before it (`sinceLastReset`).
 *
 * **The end card** says which end it was, exhausted or capped, with a Refresh
 * that starts a new sequence (`resetHomeFeed`). An empty pool is the same end
 * card, not a second empty state.
 *
 * **The next batch loads on scroll**, through a sentinel after the last card,
 * with Load more beside it as the keyboard and fallback path.
 *
 * **Nothing else reshuffles it** (ADR 0056 item 15): the query never goes
 * stale, so a remount reads the cache, and the refreshes after a like, a
 * repost, a reply, a delete or a new post pass it by (`refreshFeedCaches`).
 *
 * **Each card appears whole** (`FRONTEND-015`): through `PreparedPostNode`, a
 * skeleton until its pictures are ready. The stream is `aria-busy` while the
 * first page's cards in the window are being prepared, and never again after:
 * not for a Load more, not for a refetch.
 */
export function FeedPage() {
  const queryClient = useQueryClient();
  const feed = useInfiniteQuery({
    queryKey: FEED_PAGES_KEY,
    queryFn: ({ pageParam }) => fetchHomeFeedPage(pageParam),
    // No cursor is what asks for a new sequence.
    initialPageParam: null as string | null,
    // `null` is both the server's end and react-query's "no further page".
    getNextPageParam: (lastPage) => lastPage.next_cursor,
    select: sinceLastReset,
    // Never stale, so a remount reads the cache: a refetch starts with a
    // cursor-less first batch, which is a new mix. Only a reload or
    // `resetHomeFeed` starts one; refreshes pass it by (`refreshFeedCaches`).
    staleTime: Infinity,
    gcTime: Infinity,
  });

  const pages = feed.data?.pages ?? [];
  const items = firstOccurrences(pages);
  const end = pages.at(-1)?.end ?? null;
  const firstPageIds = new Set((pages[0]?.items ?? []).map((post) => post.id));

  // Refresh starts the new mix from its top: the button leaves with the old
  // pages, so focus goes to the heading (which a browser scrolls into view),
  // not to the body with the window still at the bottom, where the new
  // sequence's sentinel would be in view at once and load batch after batch.
  const heading = useRef<HTMLHeadingElement>(null);
  const startOver = useCallback(() => {
    heading.current?.focus();
    void resetHomeFeed(queryClient);
  }, [queryClient]);

  const { fetchNextPage } = feed;
  const loadNext = useCallback(() => {
    // A batch already in flight is left to land, not cancelled and re-asked.
    void fetchNextPage({ cancelRefetch: false });
  }, [fetchNextPage]);

  // aria-busy while the first screen's cards are being prepared, and never
  // again after (not for a Load more, not for a refetch): FRONTEND-015.
  const [shown, report] = useReducer(firstScreen, {
    preparing: new Set<number>(),
    done: false,
  });
  const onPreparing = useCallback(
    (postId: number, preparing: boolean) => report([postId, preparing]),
    [],
  );
  // Only cards still on the first page count: one deleted while it was being
  // prepared never reports again.
  const busy =
    !shown.done && [...shown.preparing].some((id) => firstPageIds.has(id));

  return (
    <section className={styles.page}>
      <h1 ref={heading} tabIndex={-1}>
        Feed
      </h1>

      {feed.isPending ? (
        <div className={styles.loading}>
          <StatusLine>Loading the feed…</StatusLine>
          {SKELETONS.map((index) => (
            <Skeleton key={index} variant="post" />
          ))}
        </div>
      ) : null}
      {feed.isError ? (
        <InlineAlert>
          We could not load the feed just now. Please try again.
        </InlineAlert>
      ) : null}

      {/*
       * Not rendered while there is nothing in it: an empty list is announced
       * as "list, 0 items", which says less than the status line above it.
       */}
      {items.length === 0 ? null : (
        <ol className={styles.stream} aria-busy={busy || undefined}>
          {items.map((post) => (
            <li key={post.id}>
              <PreparedPostNode
                post={post}
                onPreparing={
                  firstPageIds.has(post.id) ? onPreparing : undefined
                }
              />
            </li>
          ))}
        </ol>
      )}

      {/*
       * Absent rather than disabled once the feed has ended: a permanently
       * inert control is something a reader keeps trying, and there is no
       * further page for it to ever become enabled for.
       */}
      {!feed.hasNextPage ? null : (
        <div className={styles.next}>
          {/*
           * Not after a failed batch either: a fresh sentinel still in view
           * would ask again at once, and again. Load more is the retry.
           */}
          {feed.isFetchingNextPage || feed.isFetchNextPageError ? null : (
            <ScrollSentinel onReach={loadNext} />
          )}
          <Button
            type="button"
            variant="secondary"
            size="md"
            className={styles.more}
            onClick={loadNext}
            disabled={feed.isFetchingNextPage}
          >
            Load more
          </Button>
        </div>
      )}

      {end === null ? null : (
        <EmptyState
          action={
            <Button
              type="button"
              variant="secondary"
              size="md"
              onClick={startOver}
            >
              Refresh
            </Button>
          }
        >
          {END_MESSAGES[end]}
        </EmptyState>
      )}
    </section>
  );
}
