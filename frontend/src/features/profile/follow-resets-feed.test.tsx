/**
 * FRONTEND-084 — following or unfollowing someone starts the home feed over
 * (ADR 0056 item 8).
 *
 * The home feed's sequence is seeded and its cursor carries a hash of the
 * reader's follow set, so a follow changes which posts belong in it. The
 * control resets the home feed's query once the follow settles — on success
 * and on rollback alike — so the one request that follows is a first batch
 * with no cursor. Invalidating would refetch every loaded page instead: a
 * cursor-less first page and then the later ones, which is a reshuffle plus
 * requests the server answers with `reset`.
 *
 * The harness is the cheapest real one: the feed and the profile rendered side
 * by side over one `QueryClient`, so the feed is mounted (and its query
 * active) while the follow lands. Three batches are loaded first, so a refetch
 * of the loaded pages would show up as two more requests carrying cursors.
 */
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";

import {
  FakeAuthService,
  profileFound,
  renderWithAuth,
  teamsAre,
  testSession,
} from "../../test/auth";
import {
  homeFeedPage,
  homeFeedStub,
  testPostView,
  type HomeFeedStub,
} from "../../test/feed";
import { server } from "../../test/server";
import {
  VIEWED_USER_ID,
  followStub,
  followingStub,
  publicProfileStub,
  type FollowStub,
} from "../../test/users";
import { FeedPage } from "../feed/FeedPage";
import { ProfilePage } from "./ProfilePage";

const FIRST = testPostView({ id: 601, text: "First batch post" });
const SECOND = testPostView({ id: 602, text: "Second batch post" });
const THIRD = testPostView({ id: 603, text: "Third batch post" });
const FRESH = testPostView({ id: 699, text: "A new mix after the follow" });

const FOLLOW = { name: /^follow$/i } as const;
const UNFOLLOW = { name: /^unfollow$/i } as const;

interface Scene {
  feed: HomeFeedStub;
  follow: FollowStub;
  user: ReturnType<typeof userEvent.setup>;
}

/** The feed with three batches loaded, beside someone else's profile. */
async function threeBatchesBesideProfile(
  followedIds: number[],
): Promise<Scene> {
  const user = userEvent.setup();
  const feed = homeFeedStub([
    homeFeedPage([FIRST], { nextCursor: "c1" }),
    homeFeedPage([SECOND], { nextCursor: "c2" }),
    homeFeedPage([THIRD], { nextCursor: "c3" }),
  ]);
  const follow = followStub();
  server.use(
    profileFound(),
    publicProfileStub().handler,
    followingStub(followedIds).handler,
    ...follow.handlers,
    feed.handler,
  );
  renderWithAuth(
    <Routes>
      <Route
        path="/profile/:userId"
        element={
          <>
            <FeedPage />
            <ProfilePage />
          </>
        }
      />
    </Routes>,
    {
      authService: new FakeAuthService({ session: testSession() }),
      route: `/profile/${VIEWED_USER_ID}`,
    },
  );

  await screen.findByText(FIRST.text ?? "");
  await user.click(screen.getByRole("button", { name: /load more/i }));
  await screen.findByText(SECOND.text ?? "");
  await user.click(screen.getByRole("button", { name: /load more/i }));
  await screen.findByText(THIRD.text ?? "");
  expect(feed.cursors()).toEqual([null, "c1", "c2"]);

  // What the server answers a new sequence with.
  feed.answerWith(homeFeedPage([FRESH], { nextCursor: "n1" }));
  return { feed, follow, user };
}

/** The requests sent after the three batches: exactly one, with no cursor. */
async function expectOneFreshFirstBatch(feed: HomeFeedStub): Promise<void> {
  await screen.findByText(FRESH.text ?? "");
  await new Promise((resolve) => setTimeout(resolve, 50));
  const after = feed.cursors().slice(3);
  expect(after, "one GET /feed, with no cursor").toEqual([null]);
  for (const old of ["c1", "c2", "c3"]) {
    expect(after).not.toContain(old);
  }
  // The old pages are gone, not kept above the new mix.
  expect(screen.queryByText(FIRST.text ?? "")).toBeNull();
  expect(screen.queryByText(SECOND.text ?? "")).toBeNull();
  expect(screen.queryByText(THIRD.text ?? "")).toBeNull();
}

beforeEach(() => {
  server.use(teamsAre());
});

describe("a follow resets the home feed", () => {
  it("following sends exactly one GET /feed with no cursor, and none with an old one", async () => {
    const { feed, follow, user } = await threeBatchesBesideProfile([]);

    await user.click(await screen.findByRole("button", FOLLOW));

    await waitFor(() =>
      expect(follow.calls).toEqual([
        { method: "POST", userId: VIEWED_USER_ID },
      ]),
    );
    await expectOneFreshFirstBatch(feed);
  });

  it("unfollowing does the same", async () => {
    const { feed, follow, user } = await threeBatchesBesideProfile([
      VIEWED_USER_ID,
    ]);

    await user.click(await screen.findByRole("button", UNFOLLOW));

    await waitFor(() =>
      expect(follow.calls).toEqual([
        { method: "DELETE", userId: VIEWED_USER_ID },
      ]),
    );
    await expectOneFreshFirstBatch(feed);
  });

  it("a follow that fails and rolls back still resets it once", async () => {
    const { feed, follow, user } = await threeBatchesBesideProfile([]);
    follow.fail();

    await user.click(await screen.findByRole("button", FOLLOW));

    expect(await screen.findByRole("alert")).toBeInTheDocument();
    expect(await screen.findByRole("button", FOLLOW)).toBeInTheDocument();
    await expectOneFreshFirstBatch(feed);
  });

  it("sends nothing to the feed before the follow settles", async () => {
    const { feed, follow, user } = await threeBatchesBesideProfile([]);
    const release = follow.hold();

    await user.click(await screen.findByRole("button", FOLLOW));
    await waitFor(() => expect(follow.calls).toHaveLength(1));
    await new Promise((resolve) => setTimeout(resolve, 50));

    expect(feed.cursors()).toEqual([null, "c1", "c2"]);
    expect(screen.getByText(THIRD.text ?? "")).toBeInTheDocument();

    release();
    await expectOneFreshFirstBatch(feed);
  });
});
