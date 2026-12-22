/**
 * FRONTEND-084 — the home feed on ADR 0056's seeded sequence: paging by cursor,
 * dropping repeats, the end card, the scroll sentinel and the server's reset.
 *
 * `GET /feed` answers `HomeFeedPage { items, next_cursor, end, reset }`. No
 * cursor starts a new sequence, so a request without one is the thing a reader
 * sees as a reshuffle; that is why every test here reads the *cursors* the page
 * sent, in order, rather than counting requests.
 *
 * **Only a null `next_cursor` ends the sequence.** A short page, or an empty
 * one, is not an end: view assembly can drop a post, and a batch that turned
 * out to be all repeats is dropped at render. So the fixtures below serve a
 * one-item page and an empty page *with* a cursor, and expect another request.
 *
 * **The sentinel** is found the way the reader's browser finds it: an element
 * an `IntersectionObserver` watches, after the last card. It is told it
 * intersects through `src/test/intersection-observer.ts`, the stub
 * `setupTests.ts` installs when jsdom has none. Cards observe their own prepare
 * window too (`usePrepareWindow`), so the sentinel is the observed element that
 * comes after the last card and is neither inside it nor around it.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it } from "vitest";

import { FakeAuthService, renderWithAuth } from "../../test/auth";
import {
  homeFeedPage,
  homeFeedStub,
  testAuthor,
  testPostView,
  type HomeFeedEnd,
  type HomeFeedStub,
} from "../../test/feed";
import { intersect, observedElements } from "../../test/intersection-observer";
import { server } from "../../test/server";
import { FeedPage } from "./FeedPage";

const A = testPostView({ id: 201, text: "Alpha take" });
const B = testPostView({
  id: 202,
  text: "Bravo take",
  author: testAuthor({ id: 12, username: "courtside12" }),
});
const C = testPostView({ id: 203, text: "Charlie take" });
const D = testPostView({ id: 204, text: "Delta take" });
const E = testPostView({ id: 205, text: "Echo take" });
const F = testPostView({ id: 206, text: "Foxtrot take" });

const TEXTS = [A, B, C, D, E, F].map((post) => post.text ?? "");

const CAUGHT_UP = /you[’']re all caught up/i;
const NEW_MIX = /refresh for a new mix/i;
const NOTHING_HERE = "There is nothing here yet.";

function renderFeed(feed: HomeFeedStub) {
  server.use(feed.handler);
  return renderWithAuth(
    <Routes>
      <Route path="/" element={<FeedPage />} />
    </Routes>,
    { authService: new FakeAuthService(), route: "/" },
  );
}

/** Which fixture posts are on screen, top to bottom, one entry per card. */
function shown(): string[] {
  return screen
    .queryAllByRole("article")
    .filter((article) => article.parentElement?.closest("article") === null)
    .map(
      (article) =>
        TEXTS.find((text) => (article.textContent ?? "").includes(text)) ?? "",
    );
}

function loadMore(): HTMLElement | null {
  return screen.queryByRole("button", { name: /load more/i });
}

function findLoadMore(): Promise<HTMLElement> {
  return screen.findByRole("button", { name: /load more/i });
}

function refresh(): HTMLElement | null {
  return screen.queryByRole("button", { name: /^refresh$/i });
}

/**
 * The scroll sentinel: an observed element after the last card, neither inside
 * that card nor around it. `undefined` when there is none.
 */
function sentinel(): Element | undefined {
  const cards = screen.queryAllByRole("article");
  const last = cards.at(-1);
  return observedElements().find((element) => {
    if (last === undefined) return true;
    if (element.contains(last) || last.contains(element)) return false;
    return Boolean(
      last.compareDocumentPosition(element) & Node.DOCUMENT_POSITION_FOLLOWING,
    );
  });
}

async function findSentinel(): Promise<Element> {
  let found: Element | undefined;
  await waitFor(() => {
    found = sentinel();
    expect(found, "an observed element after the last card").toBeDefined();
  });
  return found as Element;
}

/** Let any request the page was going to send be sent and answered. */
async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 50));
}

describe("the home feed pages by cursor", () => {
  it("asks for the first batch with no cursor and no limit", async () => {
    const feed = homeFeedStub([homeFeedPage([A, B], { nextCursor: "c1" })]);
    renderFeed(feed);

    await screen.findByText(A.text ?? "");
    expect(feed.requests).toHaveLength(1);
    // Neither `cursor=null` nor a limit: no cursor is a new sequence, and the
    // server's default batch (4) is the batch.
    expect(feed.requests[0].cursor).toBeNull();
    expect(feed.requests[0].limit).toBeNull();
    expect(feed.requests[0].search).toBe("");
  });

  it("asks for each next batch with the previous response's next_cursor", async () => {
    const user = userEvent.setup();
    const feed = homeFeedStub([
      homeFeedPage([A, B], { nextCursor: "c1" }),
      homeFeedPage([C, D], { nextCursor: "c2" }),
      homeFeedPage([E]),
    ]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    await user.click(await findLoadMore());
    await screen.findByText(C.text ?? "");
    await user.click(await findLoadMore());
    await screen.findByText(E.text ?? "");

    expect(feed.cursors()).toEqual([null, "c1", "c2"]);
    expect(shown()).toEqual(TEXTS.slice(0, 5));
  });

  it("keeps going after a page of one item that still carries a cursor", async () => {
    const user = userEvent.setup();
    const feed = homeFeedStub([
      homeFeedPage([A], { nextCursor: "c1" }),
      homeFeedPage([B]),
    ]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    // A short page is not an end; only a null next_cursor is.
    expect(loadMore()).not.toBeNull();
    await user.click(await findLoadMore());

    await screen.findByText(B.text ?? "");
    expect(feed.cursors()).toEqual([null, "c1"]);
  });

  it("keeps going after an empty page that still carries a cursor", async () => {
    const user = userEvent.setup();
    const feed = homeFeedStub([
      homeFeedPage([A], { nextCursor: "c1" }),
      homeFeedPage([], { nextCursor: "c2" }),
      homeFeedPage([B]),
    ]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    await user.click(await findLoadMore());
    await waitFor(() => expect(feed.cursors()).toEqual([null, "c1"]));
    await waitFor(() => expect(loadMore()).not.toBeNull());
    await waitFor(() => expect(loadMore()).toBeEnabled());
    await user.click(await findLoadMore());

    await screen.findByText(B.text ?? "");
    expect(feed.cursors()).toEqual([null, "c1", "c2"]);
  });

  it("stops only when next_cursor is null", async () => {
    const user = userEvent.setup();
    const feed = homeFeedStub([
      homeFeedPage([A], { nextCursor: "c1" }),
      homeFeedPage([B]),
    ]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");
    await user.click(await findLoadMore());
    await screen.findByText(B.text ?? "");

    await waitFor(() => expect(loadMore()).toBeNull());
    await settle();
    expect(feed.cursors()).toEqual([null, "c1"]);
  });
});

describe("a post already shown is not rendered twice (ADR 0056 item 12)", () => {
  it("drops a repeat from a later batch and keeps the first occurrence where it was", async () => {
    const user = userEvent.setup();
    const feed = homeFeedStub([
      homeFeedPage([A, B], { nextCursor: "c1" }),
      homeFeedPage([C, A]),
    ]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    await user.click(await findLoadMore());
    await screen.findByText(C.text ?? "");

    expect(shown()).toEqual([A.text, B.text, C.text]);
  });

  it("drops a repeat inside one batch", async () => {
    const feed = homeFeedStub([homeFeedPage([A, B, A])]);
    renderFeed(feed);
    await screen.findByText(B.text ?? "");

    expect(shown()).toEqual([A.text, B.text]);
  });

  it("still advances past a batch made only of repeats, by Load more", async () => {
    const user = userEvent.setup();
    const feed = homeFeedStub([
      homeFeedPage([A, B], { nextCursor: "c1" }),
      homeFeedPage([B, A], { nextCursor: "c2" }),
      homeFeedPage([C]),
    ]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    await user.click(await findLoadMore());
    await waitFor(() => expect(feed.cursors()).toEqual([null, "c1"]));
    await waitFor(() => expect(loadMore()).toBeEnabled());
    expect(shown()).toEqual([A.text, B.text]);
    await user.click(await findLoadMore());

    await screen.findByText(C.text ?? "");
    expect(feed.cursors()).toEqual([null, "c1", "c2"]);
    expect(shown()).toEqual([A.text, B.text, C.text]);
  });

  it("still advances past a batch made only of repeats, by scrolling", async () => {
    const feed = homeFeedStub([
      homeFeedPage([A, B], { nextCursor: "c1" }),
      homeFeedPage([B, A], { nextCursor: "c2" }),
      homeFeedPage([C]),
    ]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    await intersect(await findSentinel());
    await waitFor(() => expect(feed.cursors()).toEqual([null, "c1"]));
    await waitFor(() => expect(loadMore()).toBeEnabled());
    await intersect(await findSentinel());

    await screen.findByText(C.text ?? "");
    expect(feed.cursors()).toEqual([null, "c1", "c2"]);
  });
});

describe("the end card (ADR 0056 item 9)", () => {
  it("says You're all caught up, with a Refresh, when the pool ran out", async () => {
    const feed = homeFeedStub([homeFeedPage([A], { end: "exhausted" })]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    expect(await screen.findByText(CAUGHT_UP)).toBeInTheDocument();
    expect(refresh()).not.toBeNull();
    expect(screen.queryByText(NEW_MIX)).toBeNull();
  });

  it("says Refresh for a new mix, with a Refresh, when the cap was reached", async () => {
    const feed = homeFeedStub([homeFeedPage([A], { end: "capped" })]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    expect(await screen.findByText(NEW_MIX)).toBeInTheDocument();
    expect(refresh()).not.toBeNull();
    expect(screen.queryByText(CAUGHT_UP)).toBeNull();
  });

  it("shows no end card while the sequence goes on", async () => {
    const feed = homeFeedStub([homeFeedPage([A], { nextCursor: "c1" })]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    expect(screen.queryByText(CAUGHT_UP)).toBeNull();
    expect(screen.queryByText(NEW_MIX)).toBeNull();
    expect(refresh()).toBeNull();
  });

  it.each<HomeFeedEnd>(["exhausted", "capped"])(
    "after an end (%s) offers no Load more and watches no sentinel",
    async (end) => {
      const user = userEvent.setup();
      const feed = homeFeedStub([
        homeFeedPage([A], { nextCursor: "c1" }),
        homeFeedPage([B], { end }),
      ]);
      renderFeed(feed);
      await screen.findByText(A.text ?? "");
      await user.click(await findLoadMore());
      await screen.findByText(B.text ?? "");
      await waitFor(() => expect(refresh()).not.toBeNull());

      expect(loadMore()).toBeNull();
      expect(sentinel()).toBeUndefined();
    },
  );

  it.each<HomeFeedEnd>(["exhausted", "capped"])(
    "Refresh (%s) drops the old pages and asks for a first batch with no cursor",
    async (end) => {
      const user = userEvent.setup();
      const feed = homeFeedStub([
        homeFeedPage([A], { nextCursor: "c1" }),
        homeFeedPage([B], { end }),
      ]);
      renderFeed(feed);
      await screen.findByText(A.text ?? "");
      await user.click(await findLoadMore());
      await screen.findByText(B.text ?? "");
      feed.answerWith(homeFeedPage([C, D], { nextCursor: "n1" }));

      await user.click(
        await screen.findByRole("button", { name: /^refresh$/i }),
      );

      await screen.findByText(C.text ?? "");
      expect(shown()).toEqual([C.text, D.text]);
      await settle();
      // One new request, with no cursor: a new sequence, and none of the old
      // pages refetched under their old cursors.
      expect(feed.cursors()).toEqual([null, "c1", null]);
      expect(screen.queryByText(CAUGHT_UP)).toBeNull();
      expect(screen.queryByText(NEW_MIX)).toBeNull();
    },
  );

  it.each<HomeFeedEnd>(["exhausted", "capped"])(
    "Refresh (%s) takes the reader to the top of the new mix: the feed's heading has focus",
    async (end) => {
      // The Refresh button leaves with the old pages, so focus would fall to
      // the body and the window would stay at the bottom, where the new
      // sequence's sentinel is at once in view and loads batch after batch.
      // Focusing the heading moves both to the top (a browser scrolls a
      // focused element into view; the browser check measures that half).
      const user = userEvent.setup();
      const feed = homeFeedStub([homeFeedPage([A, B], { end })]);
      renderFeed(feed);
      await screen.findByText(A.text ?? "");
      feed.answerWith(homeFeedPage([C, D], { nextCursor: "n1" }));

      await user.click(
        await screen.findByRole("button", { name: /^refresh$/i }),
      );

      const heading = screen.getByRole("heading", { name: "Feed" });
      await waitFor(() => expect(heading).toHaveFocus());
      await screen.findByText(C.text ?? "");
      expect(heading).toHaveFocus();
    },
  );

  it("shows the end card for an empty pool, not a second empty state", async () => {
    const feed = homeFeedStub([homeFeedPage([], { end: "exhausted" })]);
    renderFeed(feed);

    expect(await screen.findByText(CAUGHT_UP)).toBeInTheDocument();
    expect(refresh()).not.toBeNull();
    expect(screen.queryByText(NOTHING_HERE)).toBeNull();
    expect(loadMore()).toBeNull();
    expect(screen.queryAllByRole("article")).toEqual([]);
  });
});

describe("the scroll sentinel (ADR 0056 item 13)", () => {
  it("watches an element after the last card while there is a next batch", async () => {
    const feed = homeFeedStub([homeFeedPage([A, B], { nextCursor: "c1" })]);
    renderFeed(feed);
    await screen.findByText(B.text ?? "");

    const found = await findSentinel();
    const lastCard = screen.getAllByRole("article").at(-1) as HTMLElement;
    expect(
      lastCard.compareDocumentPosition(found) &
        Node.DOCUMENT_POSITION_FOLLOWING,
    ).toBeTruthy();
  });

  it("loads the next batch, by its cursor, when the sentinel intersects", async () => {
    const feed = homeFeedStub([
      homeFeedPage([A, B], { nextCursor: "c1" }),
      homeFeedPage([C]),
    ]);
    renderFeed(feed);
    await screen.findByText(B.text ?? "");

    await intersect(await findSentinel());

    await screen.findByText(C.text ?? "");
    expect(feed.cursors()).toEqual([null, "c1"]);
    expect(shown()).toEqual([A.text, B.text, C.text]);
  });

  it("starts no second request while one is in flight", async () => {
    const feed = homeFeedStub([
      homeFeedPage([A, B], { nextCursor: "c1" }),
      homeFeedPage([C], { nextCursor: "c2" }),
      homeFeedPage([D]),
    ]);
    renderFeed(feed);
    await screen.findByText(B.text ?? "");
    const found = await findSentinel();
    const release = feed.hold();

    await intersect(found);
    await waitFor(() => expect(feed.cursors()).toEqual([null, "c1"]));
    // Still in flight: the sentinel firing again must not ask again.
    for (const element of observedElements()) await intersect(element);
    await settle();
    expect(feed.cursors()).toEqual([null, "c1"]);

    release();
    await screen.findByText(C.text ?? "");
    expect(feed.cursors()).toEqual([null, "c1"]);
  });

  it("is gone once the sequence has ended", async () => {
    const feed = homeFeedStub([
      homeFeedPage([A], { nextCursor: "c1" }),
      homeFeedPage([B]),
    ]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    await intersect(await findSentinel());
    await screen.findByText(B.text ?? "");
    await waitFor(() => expect(refresh()).not.toBeNull());

    expect(sentinel()).toBeUndefined();
    // Whatever is still observed (cards' own windows) asks for nothing.
    for (const element of observedElements()) await intersect(element);
    await settle();
    expect(feed.cursors()).toEqual([null, "c1"]);
  });

  it("keeps Load more as the keyboard path beside it", async () => {
    const feed = homeFeedStub([homeFeedPage([A], { nextCursor: "c1" })]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    await findSentinel();
    expect(loadMore()).not.toBeNull();
  });
});

describe("a reset from the server (ADR 0056 item 8)", () => {
  it("replaces every loaded page with the reset page, then pages on from its cursor", async () => {
    const user = userEvent.setup();
    const feed = homeFeedStub([
      homeFeedPage([A, B], { nextCursor: "c1" }),
      homeFeedPage([C, D], { nextCursor: "c2" }),
      homeFeedPage([E], { nextCursor: "r1", reset: true }),
      homeFeedPage([F]),
    ]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");
    await user.click(await findLoadMore());
    await screen.findByText(C.text ?? "");

    await user.click(await findLoadMore());

    await screen.findByText(E.text ?? "");
    // No old posts above it: the sequence started over.
    await waitFor(() => expect(shown()).toEqual([E.text]));

    await user.click(await findLoadMore());
    await screen.findByText(F.text ?? "");
    expect(shown()).toEqual([E.text, F.text]);
    expect(feed.cursors()).toEqual([null, "c1", "c2", "r1"]);
  });

  it("does not drop a post of the reset page as a repeat of the pages it replaced", async () => {
    const user = userEvent.setup();
    const feed = homeFeedStub([
      homeFeedPage([A, B], { nextCursor: "c1" }),
      homeFeedPage([B, C], { nextCursor: "r1", reset: true }),
    ]);
    renderFeed(feed);
    await screen.findByText(A.text ?? "");

    await user.click(await findLoadMore());

    await screen.findByText(C.text ?? "");
    await waitFor(() => expect(shown()).toEqual([B.text, C.text]));
    expect(within(document.body).queryByText(A.text ?? "")).toBeNull();
  });
});
