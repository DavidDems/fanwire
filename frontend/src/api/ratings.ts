import { useQuery } from "@tanstack/react-query";

import { apiClient } from "./client";
import { ok } from "./ok";
import type { components } from "./schema";
import { SEASON_STALE_TIME } from "./stats";

/**
 * Each team's Elo in a season (FRONTEND-080): `GET
 * /predictions/seasons/{season}/ratings`, the featured model's latest rating
 * per team ([[0x09a-predictions-picks-and-reads]]). A shared read beside
 * `api/stats.ts`, because the stats navigator (`components/`) may import
 * nothing under `features/`; so it does not wait on the predictions
 * availability read, and with predictions off its one request answers 404.
 * A 404 is kept in the cache as `null`, like a reading, so the standings and
 * the team level share one request either way.
 */

export type SeasonRatingsOut = components["schemas"]["SeasonRatingsOut"];

export function ratingsKey(season: string) {
  return ["predictions", "ratings", season] as const;
}

/** The season's ratings, or `null` on a 404 (predictions off). */
export async function fetchRatings(
  season: string,
): Promise<SeasonRatingsOut | null> {
  const answer = await apiClient.GET("/predictions/seasons/{season}/ratings", {
    params: { path: { season } },
  });
  return answer.response.status === 404
    ? null
    : ok(answer, `/predictions/seasons/${season}/ratings`);
}

function toMap(body: SeasonRatingsOut | null): Map<number, number> | undefined {
  return body === null
    ? undefined
    : new Map(body.teams.map((team) => [team.team_id, team.rating]));
}

/**
 * Team id → rating for `season`; `undefined` while loading, on a failed read
 * and with predictions off, when the Elo column is absent.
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
