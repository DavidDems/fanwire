import { queryOptions } from "@tanstack/react-query";

import { apiClient } from "../../api/client";
import type { ScheduleOut } from "../../api/schedule";
import type { components } from "../../api/schema";

/**
 * The player page's reads ([[0x02c-events-routes]] "Players"):
 * `GET /events/players/{id}`, the first page of
 * `GET /events/players/{id}/games`, the season card's
 * `GET /events/players/{id}/seasons/{season}/ranks`, and the next-game
 * card's `GET /events/seasons/{season}/schedule` for one team from one day,
 * with their cache keys. The types are the generated schema's, field names
 * and all.
 *
 * The player read is one query option, `playerQuery`, shared by the player
 * page and its stats page (FRONTEND-081): the same key and freshness, so
 * "See all" from the player page asks nothing again.
 */

export type PlayerDetailOut = components["schemas"]["PlayerDetailOut"];
export type PlayerGameOut = components["schemas"]["PlayerGameOut"];
export type StatLineOut = components["schemas"]["StatLineOut"];
export type SeasonLineOut = components["schemas"]["SeasonLineOut"];
export type PlayerSeasonRanksOut =
  components["schemas"]["PlayerSeasonRanksOut"];

/** The games read's page: the API's default, sent explicitly. */
export const PLAYER_GAMES_PAGE_SIZE = 50;

export function playerKey(playerId: number) {
  return ["events", "players", playerId] as const;
}

export function playerGamesKey(playerId: number) {
  return ["events", "players", playerId, "games"] as const;
}

export function playerRanksKey(playerId: number, season: string) {
  return ["events", "players", playerId, "seasons", season, "ranks"] as const;
}

export function teamScheduleKey(season: string, teamId: number, from: string) {
  return [
    "events",
    "seasons",
    season,
    "schedule",
    { team_id: teamId, date_from: from },
  ] as const;
}

/** How long the player read is fresh: the app's 30 seconds, on the option. */
export const PLAYER_STALE_TIME = 30_000;

export function playerQuery(playerId: number) {
  return queryOptions({
    queryKey: playerKey(playerId),
    queryFn: () => fetchPlayer(playerId),
    staleTime: PLAYER_STALE_TIME,
  });
}

/**
 * The player, or `null` when there is no player with that id. A 404 is what a
 * mistyped or stale link answers, so it is a normal result; every other
 * failure throws.
 */
export async function fetchPlayer(
  playerId: number,
): Promise<PlayerDetailOut | null> {
  const { data, response } = await apiClient.GET(
    "/events/players/{player_id}",
    {
      params: { path: { player_id: playerId } },
    },
  );
  if (response.status === 404) return null;
  if (!response.ok || data === undefined)
    throw new Error(
      `GET /events/players/${playerId} answered ${response.status}`,
    );
  return data;
}

/** The first page of the player's games, newest first, as the API sends them. */
export async function fetchPlayerGames(
  playerId: number,
): Promise<PlayerGameOut[]> {
  const { data, response } = await apiClient.GET(
    "/events/players/{player_id}/games",
    {
      params: {
        path: { player_id: playerId },
        query: { offset: 0, limit: PLAYER_GAMES_PAGE_SIZE },
      },
    },
  );
  if (!response.ok || data === undefined)
    throw new Error(
      `GET /events/players/${playerId}/games answered ${response.status}`,
    );
  return data;
}

/**
 * The player's regular-season ranks in `season`, or `null` on a 404 (no
 * played regular-season line that season); every other failure throws.
 */
export async function fetchPlayerRanks(
  playerId: number,
  season: string,
): Promise<PlayerSeasonRanksOut | null> {
  const { data, response } = await apiClient.GET(
    "/events/players/{player_id}/seasons/{season}/ranks",
    { params: { path: { player_id: playerId, season } } },
  );
  if (response.status === 404) return null;
  if (!response.ok || data === undefined)
    throw new Error(
      `GET /events/players/${playerId}/seasons/${season}/ranks answered ${response.status}`,
    );
  return data;
}

/**
 * One team's games in `season` from the Eastern day `from` on, played and
 * scheduled, by date. A 404 (an unknown season or team) throws, as every
 * other failure does: the caller shows nothing either way.
 */
export async function fetchTeamSchedule(
  season: string,
  teamId: number,
  from: string,
): Promise<ScheduleOut> {
  const { data, response } = await apiClient.GET(
    "/events/seasons/{season}/schedule",
    {
      params: {
        path: { season },
        query: { team_id: teamId, date_from: from },
      },
    },
  );
  if (!response.ok || data === undefined)
    throw new Error(
      `GET /events/seasons/${season}/schedule answered ${response.status}`,
    );
  return data;
}
