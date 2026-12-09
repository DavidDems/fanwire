/**
 * FRONTEND-080: `api/ratings.ts`, each team's Elo for a season, a shared read
 * beside `api/stats.ts` for the stats navigator's standings and team level
 * (`components/` may import nothing under `features/`).
 *
 * The interface this file pins:
 *
 * - `useTeamRatings(season: string): Map<number, number> | undefined`: a map
 *   from team id to its rating (the rounded number the route sends, shown as
 *   it is), or `undefined` while loading, on a failed read, and on a 404
 *   (predictions off). A season with no ratings (`teams: []`) is an empty
 *   map, not `undefined`.
 * - It reads `GET /predictions/seasons/{season}/ratings` once, through
 *   `apiClient`, with the season in the path and no query. It does not wait
 *   on the predictions availability read: with predictions off it sends its
 *   one request, which answers 404.
 * - **The key** is `["predictions", "ratings", season]`, with the season
 *   reads' `staleTime` (`SEASON_STALE_TIME`), so a second mount for the same
 *   season sends nothing and the standings and the team level share one
 *   request.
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
  it("sends one GET /predictions/seasons/{season}/ratings, the season in the path", async () => {
    const ratings = ratingsStub();
    server.use(ratings.handler);

    const { result } = renderRatings();

    await waitFor(() => expect(result.current).toBeInstanceOf(Map));
    await settle();
    expect(ratings.requests).toHaveLength(1);
    expect(ratings.requests[0].path).toEqual({ season: SEASON });
    expect([...ratings.requests[0].query.keys()]).toEqual([]);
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

  it("answers an empty map for a season with no ratings (teams: [])", async () => {
    server.use(
      ratingsStub((season) => ({ ...testRatings(season, {}), model_key: null }))
        .handler,
    );

    const { result } = renderRatings();

    await waitFor(() => expect(result.current).toBeInstanceOf(Map));
    expect((result.current as Map<number, number>).size).toBe(0);
  });

  it("is undefined on a 404 (predictions off), after sending its one request", async () => {
    const ratings = ratingsStub(() => null);
    server.use(ratings.handler);

    const { result } = renderRatings();

    await waitFor(() => expect(ratings.requests).toHaveLength(1));
    await settle();
    expect(result.current).toBeUndefined();
    expect(ratings.requests).toHaveLength(1);
  });

  it("sends its request with no stub installed: the server's default predictions 404, and undefined", async () => {
    const seen: string[] = [];
    const record = ({ request }: { request: Request }) => {
      seen.push(new URL(request.url).pathname);
    };
    server.events.on("request:start", record);
    try {
      const { result } = renderRatings();

      await waitFor(() =>
        expect(seen).toContain(`/api/predictions/seasons/${SEASON}/ratings`),
      );
      await settle();
      expect(result.current).toBeUndefined();
      expect(
        seen.filter((path) => path.includes("/predictions/model")),
      ).toEqual([]);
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
    // Predictions off: the standings and the team level share one 404.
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
  it("is ['predictions', 'ratings', season], with the season reads' staleTime", async () => {
    server.use(ratingsStub().handler);

    const { result, client } = renderRatings();
    await waitFor(() => expect(result.current).toBeInstanceOf(Map));

    const queries = client.getQueryCache().findAll();
    expect(queries.map((query) => query.queryKey)).toEqual([
      ["predictions", "ratings", SEASON],
    ]);
    const [query] = queries;
    expect(
      (query.options as { staleTime?: unknown }).staleTime,
      "the season reads' staleTime",
    ).toBe(SEASON_STALE_TIME);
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
