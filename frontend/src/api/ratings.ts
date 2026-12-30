import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { apiClient } from "./client";
import { ok } from "./ok";
import type { components } from "./schema";
import { SEASON_STALE_TIME } from "./stats";

/**
 * The Fanwire Rating's reads (FRONTEND-083, ADR 0058): `GET /ratings/*`
 * ([[0x0A-ratings]] "The routes"). A shared module beside `api/stats.ts`,
 * because the stats navigator (`components/`) may import nothing under
 * `features/`. All are public. A 404 or 422 is "no rating" (an unknown
 * player, a season the rating has no data for) and is kept in the cache as
 * `null`, like a reading, so the standings and the team level share one
 * request either way.
 */

export type PlayerRatingsOut = components["schemas"]["PlayerRatingsOut"];
export type PlayerRatingRowOut = components["schemas"]["PlayerRatingRowOut"];
export type PlayerRatingDetailOut =
  components["schemas"]["PlayerRatingDetailOut"];
export type TeamRatingsOut = components["schemas"]["TeamRatingsOut"];
export type MethodOut = components["schemas"]["MethodOut"];

/** Rows a leaderboard page holds (the route allows up to 100). */
export const RATINGS_PAGE_SIZE = 50;

/** A 404 or 422 answer: there is no rating to show, which is not an error. */
function isAbsent(status: number): boolean {
  return status === 404 || status === 422;
}

// ------------------------------------------------------------ team ratings

export function ratingsKey(season: string) {
  return ["ratings", "teams", season] as const;
}

/** The season's team ratings, or `null` when there are none to read. */
export async function fetchRatings(
  season: string,
): Promise<TeamRatingsOut | null> {
  const answer = await apiClient.GET("/ratings/teams", {
    params: { query: { season } },
  });
  return isAbsent(answer.response.status)
    ? null
    : ok(answer, `/ratings/teams?season=${season}`);
}

function toMap(body: TeamRatingsOut | null): Map<number, number> | undefined {
  return body === null
    ? undefined
    : new Map(body.items.map((team) => [team.team_id, team.rating]));
}

/**
 * Team id → Fanwire Rating for `season`; `undefined` while loading, on a
 * failed read and for a season with no ratings, when the rating column is
 * absent (FRONTEND-082's rule).
 */
export function useTeamRatings(
  season: string,
): Map<number, number> | undefined {
  const { data } = useQuery({
    queryKey: ratingsKey(season),
    queryFn: () => fetchRatings(season),
    staleTime: SEASON_STALE_TIME,
    select: toMap,
  });
  return data;
}

// ---------------------------------------------------------- player ratings

export type RatingScope = "current" | "season" | "all-time";

export interface PlayerRatingsChoice {
  scope: RatingScope;
  /** The season, for the `season` scope only. */
  season: string | null;
  /** 1-based. */
  page: number;
}

/**
 * One leaderboard page; the previous page stays up while the next loads.
 * Provisional ratings (a player not yet seen for long enough) are ranked in
 * All-time only.
 */
export function usePlayerRatings(choice: PlayerRatingsChoice, enabled = true) {
  const { scope, season, page } = choice;
  return useQuery({
    queryKey: ["ratings", "players", scope, season, page],
    queryFn: async (): Promise<PlayerRatingsOut> => {
      const answer = await apiClient.GET("/ratings/players", {
        params: {
          query: {
            scope,
            ...(scope === "season" && season !== null ? { season } : {}),
            include_provisional: scope === "all-time",
            limit: RATINGS_PAGE_SIZE,
            offset: RATINGS_PAGE_SIZE * (page - 1),
          },
        },
      });
      return ok(answer, "/ratings/players");
    },
    staleTime: SEASON_STALE_TIME,
    placeholderData: keepPreviousData,
    enabled,
  });
}

/** One player's rating, or `null` for an id the rating does not know. */
export function usePlayerRating(playerId: number) {
  return useQuery({
    queryKey: ["ratings", "player", playerId],
    queryFn: async (): Promise<PlayerRatingDetailOut | null> => {
      const answer = await apiClient.GET("/ratings/players/{player_id}", {
        params: { path: { player_id: playerId } },
      });
      return isAbsent(answer.response.status)
        ? null
        : ok(answer, `/ratings/players/${playerId}`);
    },
    staleTime: SEASON_STALE_TIME,
  });
}

/** The published method, or `null` when the route is absent. */
export function useRatingsMethod() {
  return useQuery({
    queryKey: ["ratings", "method"],
    queryFn: async (): Promise<MethodOut | null> => {
      const answer = await apiClient.GET("/ratings/method");
      return isAbsent(answer.response.status)
        ? null
        : ok(answer, "/ratings/method");
    },
    staleTime: SEASON_STALE_TIME,
  });
}
