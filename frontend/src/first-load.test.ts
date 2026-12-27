/**
 * The first page of a guest's feed, asked for before the bundle has loaded.
 *
 * The built `index.html` starts `GET /feed` for a visitor with no stored
 * session (`src/test/auth-preload.test.ts` pins when) and leaves the answer
 * under `FIRST_LOAD` for `apiClient`. What is pinned here is the hand-over:
 * the answer is used by exactly the request it stands for, once, and never by
 * a request that carries a token. Otherwise a signed-in reader could be shown a
 * guest's feed, or one visit could cost two feed requests.
 */
import { HttpResponse, http } from "msw";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { homeFeedPage, homeFeedStub, testPostView } from "./test/feed";
import { server } from "./test/server";
import { createApiClient } from "./api/client";
import { FIRST_LOAD, loadedAsGuest, type FirstLoadHost } from "./first-load";

const host = globalThis as FirstLoadHost;

const EARLY = homeFeedPage([testPostView({ id: 1, text: "Asked for early" })]);
const LATER = homeFeedPage([testPostView({ id: 2, text: "Asked for later" })]);

function plant(answer: Promise<Response>): void {
  host[FIRST_LOAD] = {
    guest: true,
    feed: { url: new URL("/api/feed", window.location.origin).href, answer },
  };
}

let feed: ReturnType<typeof homeFeedStub>;

beforeEach(() => {
  feed = homeFeedStub([LATER]);
  server.use(feed.handler);
});

afterEach(() => {
  delete host[FIRST_LOAD];
});

const guest = () => createApiClient(() => null);

describe("loadedAsGuest", () => {
  it("is what the script found, and false without the script (the dev server)", () => {
    expect(loadedAsGuest({})).toBe(false);
    expect(loadedAsGuest({ [FIRST_LOAD]: { guest: false } })).toBe(false);
    expect(loadedAsGuest({ [FIRST_LOAD]: { guest: true } })).toBe(true);
  });
});

describe("apiClient and the early feed answer", () => {
  it("uses it for a guest's first batch, with no request of its own", async () => {
    plant(Promise.resolve(Response.json(EARLY)));

    const { data } = await guest().GET("/feed", { params: { query: {} } });

    expect(data).toEqual(EARLY);
    expect(feed.requests).toHaveLength(0);
  });

  it("uses it once: the next first batch is a new request", async () => {
    plant(Promise.resolve(Response.json(EARLY)));
    const client = guest();
    await client.GET("/feed", { params: { query: {} } });

    const { data } = await client.GET("/feed", { params: { query: {} } });

    expect(data).toEqual(LATER);
    expect(feed.requests).toHaveLength(1);
  });

  it("never gives it to a request that carries a token, nor to a guest after one", async () => {
    plant(Promise.resolve(Response.json(EARLY)));

    const member = await createApiClient(() => "id-token").GET("/feed", {
      params: { query: {} },
    });
    const afterwards = await guest().GET("/feed", { params: { query: {} } });

    expect(member.data).toEqual(LATER);
    expect(afterwards.data).toEqual(LATER);
    expect(feed.requests).toHaveLength(2);
  });

  it("leaves it for the feed when another request comes first", async () => {
    plant(Promise.resolve(Response.json(EARLY)));
    server.use(http.get("*/health", () => HttpResponse.json({ status: "ok" })));
    const client = guest();

    const health = await client.GET("/health");
    const next = await client.GET("/feed", {
      params: { query: { cursor: "c1" } },
    });
    const first = await client.GET("/feed", { params: { query: {} } });

    expect(health.data).toEqual({ status: "ok" });
    expect(next.data).toEqual(LATER);
    expect(first.data).toEqual(EARLY);
  });

  it("fails as the request itself would, and the retry asks again", async () => {
    const failed = Promise.reject<Response>(new TypeError("Failed to fetch"));
    failed.catch(() => undefined);
    plant(failed);
    const client = guest();

    await expect(
      client.GET("/feed", { params: { query: {} } }),
    ).rejects.toThrow("Failed to fetch");
    const { data } = await client.GET("/feed", { params: { query: {} } });

    expect(data).toEqual(LATER);
  });
});
