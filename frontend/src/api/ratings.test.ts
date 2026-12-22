/**
 * FRONTEND-080, repointed by FRONTEND-083: `api/ratings.ts`, each team's
 * Fanwire Rating for a season, a shared read beside `api/stats.ts` for the
 * stats navigator's standings and team level (`components/` may import
 * nothing under `features/`). The Fanwire Rating replaced the Elo the column
 * first showed (ADR 0058).
 *
 * The interface this file pins:
 *
 * - `useTeamRatings(season: string): Map<number, number> | undefined`: a map
 *   from team id to its rating (the whole number the route sends), or
 *   `undefined` while loading, on a failed read, and on a 404 or 422 (the
 *   route's answer for a season it has no ratings for). A season whose list is
 *   empty is an empty map, not `undefined`.
 * - It reads `GET /ratings/teams?season=` once, through `apiClient`.
 * - **The key** is `["ratings", "teams", season]`, with the season reads'
 *   `staleTime` (`SEASON_STALE_TIME`), so a second mount for the same season
 *   sends nothing and the standings and the team level share one request.
 *
 * The network is mocked with msw, never the client (`src/test/server.ts`).
 */
import { QueryClientProvider, type QueryClient } from "@tanstack/react-query";
import { renderHook, waitFor } from "@testing-library/react";
import { createElement, type ReactNode } from "react";
import { describe, expect, it } from "vitest";

import { readSrcFile } from "../test/css";
import { createTestQueryClient } from "../test/render";
import { server } from "../test/server";
import {
  CELTICS,
  NETS,
  RAPTORS,
  TEST_RATINGS,
  ratingsStub,
  testRatings,
} from "../test/stats";
import {
  methodStub,
  playerRatingStub,
  testPlayerRating,
} from "../test/ratings";
import { useTeamRatings } from "./ratings";
import { SEASON_STALE_TIME } from "./stats";

const SEASON = "2023-24";

function wrapperFor(client: QueryClient) {
  return function Wrapper({ children }: { children: ReactNode }) {
    return createElement(QueryClientProvider, { client }, children);
  };
}

function renderRatings(season = SEASON, client = createTestQueryClient()) {
  const hook = renderHook(
    ({ forSeason }: { forSeason: string }) => useTeamRatings(forSeason),
    { initialProps: { forSeason: season }, wrapper: wrapperFor(client) },
  );
  return { ...hook, client };
}

/** Let any request that is going to be sent be sent, and its answer land. */
async function settle(): Promise<void> {
  await new Promise((resolve) => setTimeout(resolve, 60));
}

describe("useTeamRatings", () => {
  it("sends one GET /ratings/teams, the season in the query", async () => {
    const ratings = ratingsStub();
    server.use(ratings.handler);

    const { result } = renderRatings();

    await waitFor(() => expect(result.current).toBeInstanceOf(Map));
    await settle();
    expect(ratings.requests).toHaveLength(1);
    expect(ratings.requests[0].query.get("season")).toBe(SEASON);
    expect([...ratings.requests[0].query.keys()]).toEqual(["season"]);
  });

  it("answers a map from team id to rating, the numbers as sent", async () => {
    server.use(ratingsStub().handler);

    const { result } = renderRatings();

    await waitFor(() => expect(result.current).toBeInstanceOf(Map));
    const map = result.current as Map<number, number>;
    expect(map).toEqual(
      new Map(
        Object.entries(TEST_RATINGS).map(([id, rating]) => [
          Number(id),
          rating,
        ]),
      ),
    );
    expect(map.get(CELTICS.id)).toBe(1712);
    expect(map.get(NETS.id)).toBe(1438);
    expect(map.has(RAPTORS.id)).toBe(false);
  });

  it("is undefined until the ratings arrive", async () => {
    server.use(ratingsStub().handler);

    const { result } = renderRatings();

    expect(result.current).toBeUndefined();
    await waitFor(() => expect(result.current).toBeInstanceOf(Map));
  });

  it("answers an empty map for a season with no ratings (items: [])", async () => {
    server.use(ratingsStub((season) => testRatings(season, {})).handler);

    const { result } = renderRatings();

    await waitFor(() => expect(result.current).toBeInstanceOf(Map));
    expect((result.current as Map<number, number>).size).toBe(0);
  });

  it("is undefined on a 404, after sending its one request", async () => {
    const ratings = ratingsStub(() => null);
    server.use(ratings.handler);

    const { result } = renderRatings();

    await waitFor(() => expect(ratings.requests).toHaveLength(1));
    await settle();
    expect(result.current).toBeUndefined();
    expect(ratings.requests).toHaveLength(1);
  });

  it("sends its request with no stub installed: the server's default ratings 404, and undefined", async () => {
    const seen: string[] = [];
    const record = ({ request }: { request: Request }) => {
      seen.push(new URL(request.url).pathname);
    };
    server.events.on("request:start", record);
    try {
      const { result } = renderRatings();

      await waitFor(() => expect(seen).toContain("/api/ratings/teams"));
      await settle();
      expect(result.current).toBeUndefined();
      expect(seen.filter((path) => path.includes("/predictions"))).toEqual([]);
    } finally {
      server.events.removeListener("request:start", record);
    }
  });

  it("is undefined when the ratings read fails", async () => {
    const ratings = ratingsStub();
    ratings.fail();
    server.use(ratings.handler);

    const { result } = renderRatings();

    await waitFor(() => expect(ratings.requests).toHaveLength(1));
    await settle();
    expect(result.current).toBeUndefined();
  });

  it("reads another season when the season changes", async () => {
    const ratings = ratingsStub((season) =>
      season === "2022-23"
        ? testRatings(season, { [CELTICS.id]: 1601 })
        : testRatings(season),
    );
    server.use(ratings.handler);

    const { result, rerender } = renderRatings();
    await waitFor(() => expect(result.current?.get(CELTICS.id)).toBe(1712));

    rerender({ forSeason: "2022-23" });

    await waitFor(() => expect(result.current?.get(CELTICS.id)).toBe(1601));
    expect(ratings.requests.map((request) => request.path.season)).toEqual([
      SEASON,
      "2022-23",
    ]);
  });

  it("sends nothing more when it mounts again for the same season", async () => {
    const ratings = ratingsStub();
    server.use(ratings.handler);

    const first = renderRatings();
    await waitFor(() => expect(first.result.current).toBeInstanceOf(Map));
    first.unmount();

    const second = renderRatings(SEASON, first.client);
    expect(second.result.current?.get(CELTICS.id)).toBe(1712);
    await settle();
    expect(ratings.requests).toHaveLength(1);
  });

  it("keeps a 404 like a reading: a second mount for the same season sends nothing", async () => {
    // A season with no ratings: the standings and the team level share one 404.
    const ratings = ratingsStub(() => null);
    server.use(ratings.handler);

    const first = renderRatings();
    await waitFor(() => expect(ratings.requests).toHaveLength(1));
    await settle();
    first.unmount();

    const second = renderRatings(SEASON, first.client);
    await settle();
    expect(second.result.current).toBeUndefined();
    expect(ratings.requests).toHaveLength(1);
  });
});

describe("the ratings key", () => {
  it("is ['ratings', 'teams', season], with the season reads' staleTime", async () => {
    server.use(ratingsStub().handler);

    const { result, client } = renderRatings();
    await waitFor(() => expect(result.current).toBeInstanceOf(Map));

    const queries = client.getQueryCache().findAll();
    expect(queries.map((query) => query.queryKey)).toEqual([
      ["ratings", "teams", SEASON],
    ]);
    const [query] = queries;
    expect(
      (query.options as { staleTime?: unknown }).staleTime,
      "the season reads' staleTime",
    ).toBe(SEASON_STALE_TIME);
  });
});

describe("the other Fanwire Rating reads", () => {
  it("send each one request and answer null on a 404", async () => {
    const { usePlayerRating, useRatingsMethod } = await import("./ratings");
    const player = playerRatingStub(() => testPlayerRating());
    const method = methodStub(() => null);
    server.use(player.handler, method.handler);
    const client = createTestQueryClient();
    const hook = renderHook(
      () => ({ rating: usePlayerRating(1), method: useRatingsMethod() }),
      { wrapper: wrapperFor(client) },
    );

    await waitFor(() =>
      expect(hook.result.current.rating.data?.rating).toBe(1842),
    );
    await waitFor(() => expect(hook.result.current.method.data).toBeNull());
    expect(player.requests).toHaveLength(1);
    expect(method.requests).toHaveLength(1);
  });
});

describe("api/ratings.ts's imports", () => {
  it("imports nothing under features/ (so no availability gate)", () => {
    const source = readSrcFile("api/ratings.ts").replace(
      /\/\*[\s\S]*?\*\/|(^|\s)\/\/[^\n]*/g,
      " ",
    );
    const specifiers = [
      ...source.matchAll(/\b(?:from|import)\s*\(?\s*["']([^"']+)["']/g),
    ].map((match) => match[1]);

    expect(specifiers.length, "imports parsed").toBeGreaterThan(0);
    expect(
      specifiers.filter((specifier) => /features\//.test(specifier)),
    ).toEqual([]);
  });
});
