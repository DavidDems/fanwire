/**
 * FRONTEND-084 — the mix stays until the reader asks for a new one (ADR 0056
 * item 15).
 *
 * The home feed is a seeded sequence and a request with no cursor mints a new
 * seed, so any refetch of the home feed's query is a reshuffle under the
 * reader's thumb: an infinite query's refetch always starts with the first
 * page, which carries no cursor. A like, a repost, a delete, a reply in the
 * thread modal and a new post from the composer each used to refresh the feed
 * (`PostAction`, `PostMenu`, `ThreadModal`, `ComposePage`), and remounting the
 * page after the client's `staleTime` refetched it too. Each is pinned here the
 * same way: after it, no `GET /feed` without a cursor, and the cards underneath
 * in the order they were.
 *
 * Driven through the real route table (`renderAppAt`), whose test client has
 * no `staleTime` at all: every remount is "after the staleTime", so leaving
 * home and coming back is asserted at the worst case without mocking time.
 *
 * Every later answer of the feed stub is a *different* order (`SHUFFLED`), so a
 * refetch that slipped through would also show as a changed order.
 */
import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { RequestHandler } from "msw";
import { describe, expect, it } from "vitest";

import { renderAppAt } from "../../test/app-route";
import { createPost, gamesAre } from "../../test/compose";
import {
  homeFeedPage,
  homeFeedStub,
  likeStub,
  repostStub,
  testAuthor,
  testPostView,
  threadView,
  type HomeFeedStub,
} from "../../test/feed";
import { signedInShown } from "../../test/post-about";
import { deletePostStub, openMenu, ownPost } from "../../test/post-menu";
import {
  articlesUnderneath,
  cardUnderneath,
  openDialog,
  replyStub,
  threadServer,
  timestampLink,
} from "../../test/thread";
import { VIEWED_USER_ID } from "../../test/users";

const ONE_TEXT = "Raptors in six";
const MINE_TEXT = "My own take on the trade";
const THREE_TEXT = "The bench won that game";
const NEW_TEXT = "Fresh off the press";
const REPLY_TEXT = "Agreed, the bench was the story";

const ONE = testPostView({
  id: 101,
  text: ONE_TEXT,
  author: testAuthor({ id: 11, username: "courtside11" }),
});
const MINE = ownPost({ id: 301, text: MINE_TEXT });
const THREE = testPostView({
  id: 103,
  text: THREE_TEXT,
  author: testAuthor({ id: 13, username: "courtside13" }),
});

const TEXTS = [ONE_TEXT, MINE_TEXT, THREE_TEXT];

/**
 * What any later read of the feed answers: another mix, in another order (and
 * without the member's own post, so it also stands for the server's answer
 * after that post is deleted).
 */
const SHUFFLED = homeFeedPage([THREE, ONE], { nextCursor: "x1" });

/** The fixture posts on the page underneath any dialog, top to bottom. */
function order(): string[] {
  return articlesUnderneath()
    .filter((article) => article.parentElement?.closest("article") === null)
    .map(
      (article) =>
        TEXTS.find((text) => (article.textContent ?? "").includes(text)) ?? "",
    );
}

/** Let any refetch the action was going to start be sent and answered. */
async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 100));
}

/** No new sequence was asked for after the first `already` requests. */
function expectNoNewSequence(feed: HomeFeedStub, already: number): void {
  const later = feed.cursors().slice(already);
  expect(later, "no GET /feed without a cursor").not.toContain(null);
}

/** The member's home feed with both batches loaded. */
async function homeLoaded(extra: RequestHandler[] = []) {
  const user = userEvent.setup();
  const feed = homeFeedStub([
    homeFeedPage([ONE, MINE], { nextCursor: "c1" }),
    homeFeedPage([THREE], { end: "exhausted" }),
  ]);
  const app = renderAppAt("/", "member", [feed.handler, gamesAre(), ...extra]);
  await signedInShown();
  await screen.findByText(ONE_TEXT);
  await user.click(screen.getByRole("button", { name: /load more/i }));
  await screen.findByText(THREE_TEXT);
  expect(order()).toEqual(TEXTS);
  expect(feed.cursors()).toEqual([null, "c1"]);
  feed.answerWith(SHUFFLED);
  return { user, app, feed, reads: feed.requests.length };
}

describe("an action on a card does not reshuffle the home feed", () => {
  it("a like", async () => {
    const like = likeStub();
    const { user, feed, reads } = await homeLoaded(like.handlers);

    await user.click(
      within(cardUnderneath(ONE_TEXT)).getByRole("button", { name: "Like" }),
    );

    await waitFor(() =>
      expect(like.calls).toEqual([{ method: "POST", postId: ONE.id }]),
    );
    await settle();
    expectNoNewSequence(feed, reads);
    expect(order()).toEqual(TEXTS);
    // The like itself still shows, from the cache.
    expect(
      within(cardUnderneath(ONE_TEXT)).getByRole("button", { name: "Like" }),
    ).toHaveAttribute("aria-pressed", "true");
  });

  it("a repost", async () => {
    const repost = repostStub();
    const { user, feed, reads } = await homeLoaded(repost.handlers);

    await user.click(
      within(cardUnderneath(THREE_TEXT)).getByRole("button", {
        name: "Repost",
      }),
    );

    await waitFor(() =>
      expect(repost.calls).toEqual([{ method: "POST", postId: THREE.id }]),
    );
    await settle();
    expectNoNewSequence(feed, reads);
    expect(order()).toEqual(TEXTS);
  });

  it("a delete from the card's menu", async () => {
    const deletion = deletePostStub();
    const { user, feed, reads } = await homeLoaded([deletion.handler]);

    const menu = await openMenu(user, cardUnderneath(MINE_TEXT));
    await user.click(within(menu).getByRole("menuitem", { name: "Delete" }));
    const confirm = await screen.findByRole("alertdialog", {
      name: "Delete this post?",
    });
    await user.click(within(confirm).getByRole("button", { name: "Delete" }));

    await waitFor(() => expect(deletion.calls).toEqual([MINE.id]));
    await waitFor(() => expect(screen.queryByText(MINE_TEXT)).toBeNull());
    await settle();
    expectNoNewSequence(feed, reads);
    // The deleted card is gone; the others keep their places.
    expect(order()).toEqual([ONE_TEXT, THREE_TEXT]);
  });

  it("a reply posted in the thread modal", async () => {
    const thread = threadServer([threadView(ONE, [])]);
    const replies = replyStub();
    const { user, app, feed, reads } = await homeLoaded([
      thread.handler,
      replies.handler,
    ]);

    await user.click(timestampLink(cardUnderneath(ONE_TEXT)));
    const dialog = await screen.findByRole("dialog", { name: "Thread" });
    await user.type(await within(dialog).findByRole("textbox"), REPLY_TEXT);
    await user.click(within(dialog).getByRole("button", { name: "Reply" }));
    await waitFor(() => expect(replies.bodies).toHaveLength(1));
    await waitFor(() =>
      expect(within(dialog).getByRole("textbox")).toHaveValue(""),
    );
    await settle();
    expectNoNewSequence(feed, reads);
    expect(order()).toEqual(TEXTS);

    await user.click(within(dialog).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(openDialog()).toBeNull());
    expect(app.router.state.location.pathname).toBe("/");
    await settle();
    expectNoNewSequence(feed, reads);
    expect(order()).toEqual(TEXTS);
  });

  it("a new post from the composer", async () => {
    // Where the composer takes its author afterwards is the implementation's
    // choice (their profile, or the thread); wherever it is, the home feed is
    // the same mix when they come back to it.
    const { user, app, feed, reads } = await homeLoaded([createPost()]);

    await user.click(screen.getByRole("button", { name: "Compose a post" }));
    const dialog = await screen.findByRole("dialog", { name: "Compose" });
    await user.type(
      await within(dialog).findByRole("textbox", { name: /post/i }),
      NEW_TEXT,
    );
    await user.click(within(dialog).getByRole("button", { name: /^post$/i }));
    await waitFor(() =>
      expect(screen.queryByRole("dialog", { name: "Compose" })).toBeNull(),
    );
    await settle();
    expectNoNewSequence(feed, reads);

    if (app.router.state.location.pathname !== "/") {
      await app.router.navigate("/");
    }
    await screen.findByText(ONE_TEXT);
    await settle();
    expectNoNewSequence(feed, reads);
    expect(order()).toEqual(TEXTS);
  });
});

describe("leaving home and coming back does not reshuffle it", () => {
  it("to a profile and back", async () => {
    const { app, feed, reads } = await homeLoaded();

    await app.router.navigate(`/profile/${VIEWED_USER_ID}`);
    await waitFor(() => expect(screen.queryByText(ONE_TEXT)).toBeNull());
    await app.router.navigate(-1);
    await screen.findByText(THREE_TEXT);
    await settle();

    expectNoNewSequence(feed, reads);
    expect(order()).toEqual(TEXTS);
  });

  it("to a thread's own address and back", async () => {
    const thread = threadServer([threadView(THREE, [])]);
    const { app, feed, reads } = await homeLoaded([thread.handler]);

    await app.router.navigate(`/posts/${THREE.id}`);
    await waitFor(() => expect(thread.requests).toContain(THREE.id));
    await app.router.navigate(-1);
    await waitFor(() => expect(openDialog()).toBeNull());
    await screen.findByText(THREE_TEXT);
    await settle();

    expectNoNewSequence(feed, reads);
    expect(order()).toEqual(TEXTS);
  });
});
