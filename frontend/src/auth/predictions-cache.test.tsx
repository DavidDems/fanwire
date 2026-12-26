/**
 * TRACK50-005: viewer-free predictions keys must forget the previous member.
 * Removing the real sign-out reset must fail these assertions. The client uses
 * the app's 30-second default; real prediction helpers retain their overrides.
 */
import {
  QueryClient,
  QueryClientProvider,
  useQuery,
} from "@tanstack/react-query";
import { act, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { HttpResponse, http } from "msw";
import { Outlet, RouterProvider, createMemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";

import { setTokenProvider } from "../api/client";
import type { components } from "../api/schema";
import { ProfilePage } from "../features/profile/ProfilePage";
import {
  predictionGameQuery,
  predictionKeys,
} from "../features/predictions/api";
import { RankingsPage } from "../features/predictions/RankingsPage";
import { arrangeVisitor } from "../test/app-route";
import { FakeAuthService, testProfile, testSession } from "../test/auth";
import { testMyPick } from "../test/my-picks";
import {
  predictionsOn,
  testPick,
  testPredictionGame,
} from "../test/predictions";
import { server } from "../test/server";
import { useSignOut } from "./account";
import { AuthProvider, useAuth } from "./AuthContext";
import { installTokenProvider } from "./tokenProvider";

type Board = components["schemas"]["PredictionBoardOut"];
type BoardMe = components["schemas"]["PredictionBoardMeOut"];
type PredictionGame = components["schemas"]["PredictionGameOut"];
type MyPicks = components["schemas"]["MyPicksOut"];

const A_EMAIL = "viewer-a@example.test";
const B_EMAIL = "viewer-b@example.test";
const A_TOKEN = "synthetic-viewer-a";
const B_TOKEN = "synthetic-viewer-b";
const GAME_ID = 22600301;

const A_ME: BoardMe = {
  rank: 3,
  user: {
    id: 101,
    username: "viewer_a",
    avatar_inner_color: null,
    avatar_outer_color: null,
    profile_picture_key: null,
  },
  points: 31,
  won: 3,
  lost: 1,
  accuracy: 0.75,
  model_won: null,
  model_lost: null,
};
const B_ME: BoardMe = {
  rank: 8,
  user: {
    id: 202,
    username: "viewer_b",
    avatar_inner_color: null,
    avatar_outer_color: null,
    profile_picture_key: null,
  },
  points: 57,
  won: 5,
  lost: 2,
  accuracy: 0.7143,
  model_won: null,
  model_lost: null,
};

const A_GAME = testPredictionGame({
  nba_game_id: GAME_ID,
  lock_at: "2026-11-29T00:30:00Z",
  state: "open",
  my_pick: testPick({
    id: 4101,
    nba_game_id: GAME_ID,
    side: "away",
    picked_team_id: 2,
  }),
});
const B_GAME = testPredictionGame({
  nba_game_id: GAME_ID,
  lock_at: "2026-11-29T00:30:00Z",
  state: "open",
  my_pick: testPick({
    id: 5202,
    nba_game_id: GAME_ID,
    side: "home",
    picked_team_id: 16,
  }),
});
const GUEST_GAME: PredictionGame = { ...A_GAME, my_pick: null };

const A_PICKS: MyPicks = {
  picks: [
    testMyPick({
      id: 6101,
      picked_team: { id: 2, name: "A picked team", abbreviation: "BOS" },
    }),
  ],
  next_before_id: null,
};
const B_PICKS: MyPicks = {
  picks: [
    testMyPick({
      id: 7202,
      side: "home",
      picked_team: { id: 16, name: "B picked team", abbreviation: "MIA" },
      opponent: { id: 2, name: "Boston Celtics", abbreviation: "BOS" },
    }),
  ],
  next_before_id: null,
};

/** The existing auth interface double with distinct synthetic request identities. */
class ViewerAuthService extends FakeAuthService {
  override async getIdToken(): Promise<string | null> {
    if (this.session === null) return null;
    return this.session.email === A_EMAIL ? A_TOKEN : B_TOKEN;
  }
}

function SessionControls() {
  const auth = useAuth();
  const signOut = useSignOut();
  return (
    <>
      <p>Session: {auth.status}</p>
      <button type="button" onClick={signOut}>
        End test session
      </button>
      <button
        type="button"
        onClick={() =>
          void auth.signIn({ email: B_EMAIL, password: "synthetic-password" })
        }
      >
        Begin B session
      </button>
      <Outlet />
    </>
  );
}

/** Observe the real public query's viewer field without adding a test auth gate. */
function GameRead() {
  const { data } = useQuery(predictionGameQuery(GAME_ID));
  return (
    <p>
      {data === undefined
        ? "Game loading"
        : `Game pick: ${data?.my_pick?.id ?? "none"}`}
    </p>
  );
}

interface RecordedRead {
  path: string;
  scope: string | null;
  authorization: string | null;
}

function board(me: BoardMe | null, following: boolean): Board {
  return {
    entries:
      following && me !== null
        ? [
            {
              rank: 1,
              user: {
                ...me.user,
                id: me.user.id + 1000,
                username: me.user.id === 101 ? "a_followed" : "b_followed",
              },
              points: 70,
              won: 7,
              lost: 2,
              accuracy: 0.7778,
              model_won: null,
              model_lost: null,
            },
          ]
        : [],
    me,
    model_row: null,
    next_before_rank: null,
  };
}

function arrangeReads(holdA?: Promise<void>) {
  const requests: RecordedRead[] = [];
  function record(request: Request) {
    const url = new URL(request.url);
    const authorization = request.headers.get("Authorization");
    requests.push({
      path: url.pathname,
      scope: url.searchParams.get("scope"),
      authorization,
    });
    return authorization;
  }
  arrangeVisitor("member");
  server.use(
    predictionsOn().handler,
    http.get("*/users/me", ({ request }) => {
      const b = request.headers.get("Authorization") === `Bearer ${B_TOKEN}`;
      return HttpResponse.json(
        testProfile({
          id: b ? 202 : 101,
          username: b ? "viewer_b" : "viewer_a",
        }),
      );
    }),
    http.get("*/predictions/games/:game", async ({ request }) => {
      const token = record(request);
      if (token === `Bearer ${A_TOKEN}` && holdA !== undefined) {
        await holdA;
      }
      return HttpResponse.json(
        token === `Bearer ${A_TOKEN}`
          ? A_GAME
          : token === `Bearer ${B_TOKEN}`
            ? B_GAME
            : GUEST_GAME,
      );
    }),
    http.get("*/predictions/leaderboards", ({ request }) => {
      const token = record(request);
      const following =
        new URL(request.url).searchParams.get("scope") === "following";
      if (following && token === null)
        return HttpResponse.json(
          { detail: "Not authenticated" },
          { status: 401 },
        );
      return HttpResponse.json(
        board(
          token === `Bearer ${A_TOKEN}`
            ? A_ME
            : token === `Bearer ${B_TOKEN}`
              ? B_ME
              : null,
          following,
        ),
      );
    }),
    http.get("*/predictions/me/picks", ({ request }) => {
      const token = record(request);
      if (token === null)
        return HttpResponse.json(
          { detail: "Not authenticated" },
          { status: 401 },
        );
      return HttpResponse.json(
        token === `Bearer ${A_TOKEN}` ? A_PICKS : B_PICKS,
      );
    }),
  );
  return requests;
}

const clients: QueryClient[] = [];

function openSession(path: string) {
  const service = new ViewerAuthService({
    session: testSession({ email: A_EMAIL }),
  });
  installTokenProvider(service);
  const client = new QueryClient({
    defaultOptions: {
      queries: { retry: false, staleTime: 30_000, refetchOnWindowFocus: false },
      mutations: { retry: false },
    },
  });
  clients.push(client);
  const router = createMemoryRouter(
    [
      {
        element: <SessionControls />,
        children: [
          { path: "/game", element: <GameRead /> },
          { path: "/rankings", element: <RankingsPage /> },
          { path: "/profile/:userId", element: <ProfilePage /> },
        ],
      },
    ],
    { initialEntries: [path] },
  );
  const view = render(
    <QueryClientProvider client={client}>
      <AuthProvider authService={service}>
        <RouterProvider router={router} />
      </AuthProvider>
    </QueryClientProvider>,
  );
  return { client, router, view };
}

async function navigate(
  router: ReturnType<typeof createMemoryRouter>,
  path: string,
) {
  await act(async () => {
    await router.navigate(path);
  });
}

function privateGuestReads(requests: RecordedRead[]) {
  return requests.filter(
    (request) =>
      request.authorization === null &&
      (request.scope === "following" ||
        request.path.endsWith("/predictions/me/picks")),
  );
}

afterEach(() => {
  for (const client of clients.splice(0)) client.clear();
  setTokenProvider(() => null);
  vi.useRealTimers();
});

describe(
  "prediction viewer data across account changes",
  { timeout: 15_000 },
  () => {
    it("forgets A's game, boards and own picks before the same cache serves guests and B", async () => {
      vi.useFakeTimers({ shouldAdvanceTime: true, toFake: ["Date"] });
      vi.setSystemTime(new Date("2026-11-28T17:00:00Z"));
      const user = userEvent.setup();
      const requests = arrangeReads();
      const { client, router } = openSession("/game");
      await screen.findByText("Game pick: 4101");
      await navigate(router, "/rankings");
      await screen.findByRole("link", { name: "viewer_a" });
      await navigate(router, "/rankings?scope=following");
      await screen.findByRole("link", { name: "a_followed" });
      await navigate(router, "/profile/101");
      await screen.findByText("Your pick: A picked team");

      await user.click(
        screen.getByRole("button", { name: "End test session" }),
      );
      await screen.findByText("Session: anonymous");
      expect(screen.queryByText("Your pick: A picked team")).toBeNull();
      expect(client.getQueryData(predictionKeys.game(GAME_ID))).toBeUndefined();
      expect(
        client.getQueryData(
          predictionKeys.leaderboard({
            board: "points",
            period: "month",
            key: "2026-11",
            scope: "global",
          }),
        ),
      ).toBeUndefined();
      expect(
        client.getQueryData(
          predictionKeys.leaderboard({
            board: "points",
            period: "month",
            key: "2026-11",
            scope: "following",
          }),
        ),
      ).toBeUndefined();
      expect(
        client.getQueryData(predictionKeys.myPicks("2026-27", "open")),
      ).toBeUndefined();

      await navigate(router, "/rankings?scope=following");
      await screen.findByText("Sign in to see your friends");
      expect(screen.queryByRole("link", { name: "a_followed" })).toBeNull();
      expect(privateGuestReads(requests)).toEqual([]);

      await user.click(screen.getByRole("button", { name: "Begin B session" }));
      await screen.findByRole("link", { name: "b_followed" });
      expect(screen.queryByRole("link", { name: "a_followed" })).toBeNull();
      expect(screen.queryByRole("link", { name: "viewer_a" })).toBeNull();
      await navigate(router, "/rankings");
      await screen.findByRole("link", { name: "viewer_b" });
      expect(screen.queryByRole("link", { name: "viewer_a" })).toBeNull();
      await navigate(router, "/game");
      await screen.findByText("Game pick: 5202");
      expect(screen.queryByText("Game pick: 4101")).toBeNull();
      await navigate(router, "/profile/202");
      await screen.findByText("Your pick: B picked team");
      expect(screen.queryByText("Your pick: A picked team")).toBeNull();
      expect(privateGuestReads(requests)).toEqual([]);
      expect(
        requests.some(
          (request) =>
            request.authorization === `Bearer ${B_TOKEN}` &&
            request.path.endsWith("/predictions/me/picks"),
        ),
      ).toBe(true);
    });

    it("does not restore A's viewer pick when A's response arrives after sign-out", async () => {
      const user = userEvent.setup();
      let release = () => {};
      let answered = () => {};
      const wait = new Promise<void>((resolve) => {
        release = resolve;
      });
      const responseReturned = new Promise<void>((resolve) => {
        answered = resolve;
      });
      function responseArrived({ request }: { request: Request }) {
        if (
          new URL(request.url).pathname.endsWith(
            `/predictions/games/${GAME_ID}`,
          ) &&
          request.headers.get("Authorization") === `Bearer ${A_TOKEN}`
        )
          answered();
      }
      server.events.on("response:mocked", responseArrived);
      const requests = arrangeReads(wait);
      const { client, router } = openSession("/game");
      try {
        await waitFor(() =>
          expect(
            requests.some(
              (request) => request.authorization === `Bearer ${A_TOKEN}`,
            ),
          ).toBe(true),
        );
        await user.click(
          screen.getByRole("button", { name: "End test session" }),
        );
        await screen.findByText("Session: anonymous");
        await screen.findByText("Game pick: none");
        await act(async () => {
          release();
          await responseReturned;
        });
        await waitFor(() => expect(client.isFetching()).toBe(0));
        expect(
          client.getQueryData<PredictionGame>(predictionKeys.game(GAME_ID))
            ?.my_pick,
        ).toBeNull();
        expect(screen.queryByText("Game pick: 4101")).toBeNull();

        await navigate(router, "/rankings");
        await user.click(
          screen.getByRole("button", { name: "Begin B session" }),
        );
        await screen.findByText("Session: authenticated");
        await navigate(router, "/game");
        await screen.findByText("Game pick: 5202");
        expect(screen.queryByText("Game pick: 4101")).toBeNull();
      } finally {
        release();
        server.events.removeListener("response:mocked", responseArrived);
      }
    });
  },
);
