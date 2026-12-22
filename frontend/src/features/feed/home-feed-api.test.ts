/**
 * FRONTEND-084 at the helpers: `fetchHomeFeedPage` reads one batch of the home
 * feed's sequence (`GET /feed?cursor=`, `HomeFeedPage`), and `resetHomeFeed`
 * is the one way anything outside the page starts that sequence over.
 *
 * **No cursor is a new sequence**, so the first batch sends no `cursor` at all
 * (never `cursor=null`, which the route would have to decode and refuse), and
 * no `limit`: the server's default is the batch.
 *
 * **Reset, not invalidate.** Invalidating an infinite query refetches every
 * loaded page: the first refetch carries no cursor, so it mints a new seed, and
 * the later pages follow from it or from stale cursors. Resetting drops the
 * pages, so the one request that follows is a first batch. What is pinned here
 * is the difference a test can see from the cache: after a reset the home
 * feed's entry holds no pages, and the other `["feed", …]` entries are left as
 * they were.
 */
import { QueryClient } from "@tanstack/react-query";
import { HttpResponse, http } from "msw";
import { describe, expect, it } from "vitest";

import {
  homeFeedPage,
  homeFeedStub,
  testPostView,
  threadView,
} from "../../test/feed";
import { server } from "../../test/server";
import {
  FEED_PAGES_KEY,
  fetchHomeFeedPage,
  resetHomeFeed,
  threadKey,
  type HomeFeedPageBody,
} from "./api";

const POST = testPostView({ id: 301, text: "A batch of one" });

describe("fetchHomeFeedPage", () => {
  it("sends no cursor and no limit for the first batch, and returns the body", async () => {
    const body: HomeFeedPageBody = homeFeedPage([POST], { nextCursor: "c1" });
    const feed = homeFeedStub([body]);
    server.use(feed.handler);

    await expect(fetchHomeFeedPage(null)).resolves.toEqual(body);
    expect(feed.requests).toHaveLength(1);
    expect(feed.requests[0].search).toBe("");
  });

  it("sends the cursor it is given, verbatim, and still no limit", async () => {
    const feed = homeFeedStub([homeFeedPage([POST])]);
    server.use(feed.handler);

    await fetchHomeFeedPage("eyJzZWVkIjo0Mn0");

    expect(feed.requests[0].cursor).toBe("eyJzZWVkIjo0Mn0");
    expect(feed.requests[0].limit).toBeNull();
  });

  it("returns the end and the reset flag as the server sent them", async () => {
    const body = homeFeedPage([POST], { nextCursor: "r1", reset: true });
    server.use(homeFeedStub([body]).handler);

    const page = await fetchHomeFeedPage("stale");

    expect(page.reset).toBe(true);
    expect(page.next_cursor).toBe("r1");
    expect(page.end).toBeNull();
  });

  it.each([422, 500])("rejects when GET /feed answers %i", async (status) => {
    server.use(
      http.get("*/feed", () =>
        HttpResponse.json({ detail: "refused" }, { status }),
      ),
    );

    await expect(fetchHomeFeedPage("bad")).rejects.toThrow();
  });
});

describe("resetHomeFeed", () => {
  function seeded(): QueryClient {
    const queryClient = new QueryClient({
      defaultOptions: { queries: { retry: false } },
    });
    queryClient.setQueryData(FEED_PAGES_KEY, {
      pages: [
        homeFeedPage([POST], { nextCursor: "c1" }),
        homeFeedPage([], { nextCursor: "c2" }),
      ],
      pageParams: [null, "c1"],
    });
    queryClient.setQueryData(threadKey(POST.id), threadView(POST));
    return queryClient;
  }

  it("drops the home feed's loaded pages", async () => {
    const queryClient = seeded();

    await resetHomeFeed(queryClient);

    // Invalidating would keep the pages (and refetch them all); a reset
    // leaves nothing to refetch from an old cursor.
    expect(queryClient.getQueryData(FEED_PAGES_KEY)).toBeUndefined();
  });

  it("leaves every other feed entry alone", async () => {
    const queryClient = seeded();

    await resetHomeFeed(queryClient);

    expect(queryClient.getQueryData(threadKey(POST.id))).toEqual(
      threadView(POST),
    );
    expect(queryClient.getQueryState(threadKey(POST.id))?.isInvalidated).toBe(
      false,
    );
  });
});
