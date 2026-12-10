/**
 * A profile lists the posts its user made.
 *
 * Every profile used to say "No posts yet." whatever the user had posted, even
 * with their post on the feed: nothing read their posts. Both variants now read
 * `GET /feed/user/{user_id}` for the id in the path — someone else's profile
 * whether or not the viewer follows them, and the viewer's own — and page it by
 * `next_before_id`, as the feed does.
 */
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse, http } from "msw";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it } from "vitest";

import type { components } from "../../api/schema";
import {
  FakeAuthService,
  renderWithAuth,
  teamsAre,
  testProfile,
  testSession,
} from "../../test/auth";
import { feedPage, testAuthor, testPostView } from "../../test/feed";
import { server } from "../../test/server";
import {
  VIEWED_USERNAME,
  VIEWED_USER_ID,
  followingStub,
  meStub,
  publicProfileStub,
} from "../../test/users";
import { ProfilePage } from "./ProfilePage";

type FeedPageBody = components["schemas"]["FeedPage"];

interface UserPostsRequest {
  userId: number;
  beforeId: string | null;
}

/** `GET /feed/user/{user_id}` → the pages in order, the last one repeating. */
function userPostsStub(pages: FeedPageBody[]) {
  const requests: UserPostsRequest[] = [];
  let served = 0;
  return {
    requests,
    handler: http.get<{ user_id: string }>(
      "*/feed/user/:user_id",
      ({ params, request }) => {
        requests.push({
          userId: Number(params.user_id),
          beforeId: new URL(request.url).searchParams.get("before_id"),
        });
        const page = pages[Math.min(served, pages.length - 1)];
        served += 1;
        return HttpResponse.json<FeedPageBody>(page);
      },
    ),
  };
}

function renderProfile(userId: number) {
  return renderWithAuth(
    <Routes>
      <Route path="/profile/:userId" element={<ProfilePage />} />
    </Routes>,
    {
      authService: new FakeAuthService({ session: testSession() }),
      route: `/profile/${userId}`,
    },
  );
}

const viewedAuthor = testAuthor({
  id: VIEWED_USER_ID,
  username: VIEWED_USERNAME,
});

beforeEach(() => {
  server.use(teamsAre(), meStub().handler, followingStub().handler);
});

describe("a profile's posts", () => {
  it("lists someone else's posts on their profile, though the viewer does not follow them", async () => {
    server.use(publicProfileStub().handler);
    const posts = userPostsStub([
      feedPage([
        testPostView({
          id: 31,
          text: "Second take on the game",
          author: viewedAuthor,
        }),
        testPostView({
          id: 30,
          text: "First take on the game",
          author: viewedAuthor,
        }),
      ]),
    ]);
    server.use(posts.handler);

    renderProfile(VIEWED_USER_ID);

    expect(
      await screen.findByText("Second take on the game"),
    ).toBeInTheDocument();
    expect(screen.getByText("First take on the game")).toBeInTheDocument();
    expect(screen.queryByText("No posts yet.")).not.toBeInTheDocument();
    expect(posts.requests[0]).toEqual({
      userId: VIEWED_USER_ID,
      beforeId: null,
    });
  });

  it("lists the signed-in user's own posts on their own profile", async () => {
    const own = testProfile();
    const posts = userPostsStub([
      feedPage([
        testPostView({
          id: 40,
          text: "My own post",
          author: testAuthor({ id: own.id, username: own.username }),
        }),
      ]),
    ]);
    server.use(posts.handler);

    renderProfile(own.id);

    expect(await screen.findByText("My own post")).toBeInTheDocument();
    expect(posts.requests[0]?.userId).toBe(own.id);
  });

  it("says there are no posts when the user has none", async () => {
    server.use(
      publicProfileStub().handler,
      userPostsStub([feedPage([])]).handler,
    );

    renderProfile(VIEWED_USER_ID);

    expect(await screen.findByText("No posts yet.")).toBeInTheDocument();
  });

  it("loads the next page from next_before_id", async () => {
    server.use(publicProfileStub().handler);
    const posts = userPostsStub([
      feedPage(
        [testPostView({ id: 51, text: "Newer post", author: viewedAuthor })],
        51,
      ),
      feedPage(
        [testPostView({ id: 50, text: "Older post", author: viewedAuthor })],
        null,
      ),
    ]);
    server.use(posts.handler);
    const user = userEvent.setup();

    renderProfile(VIEWED_USER_ID);
    await screen.findByText("Newer post");
    await user.click(screen.getByRole("button", { name: "Load more" }));

    expect(await screen.findByText("Older post")).toBeInTheDocument();
    expect(posts.requests[1]).toEqual({
      userId: VIEWED_USER_ID,
      beforeId: "51",
    });
    await waitFor(() =>
      expect(
        screen.queryByRole("button", { name: "Load more" }),
      ).not.toBeInTheDocument(),
    );
  });

  it("says the posts could not be loaded when the read fails", async () => {
    server.use(
      publicProfileStub().handler,
      http.get("*/feed/user/:user_id", () =>
        HttpResponse.json({}, { status: 500 }),
      ),
    );

    renderProfile(VIEWED_USER_ID);

    expect(
      await screen.findByText(/could not load these posts/i),
    ).toBeInTheDocument();
  });
});
