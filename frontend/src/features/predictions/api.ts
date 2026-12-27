import {
  infiniteQueryOptions,
  queryOptions,
  type QueryClient,
} from "@tanstack/react-query";

import { apiClient } from "../../api/client";
import { fetchPredictionGame } from "../../api/predictions";
import { ok } from "../../api/ok";
import type { components, operations } from "../../api/schema";
import {
  PREDICTIONS_KEY_ROOT,
  fetchModelRecord,
  modelKey,
  type ModelRecord,
} from "./available";

export { PREDICTIONS_KEY_ROOT, fetchModelRecord, type ModelRecord };

/**
 * The predictions data layer ([[0x09-predictions]] Routes), in the pattern of
 * `api/schedule.ts` and `features/games/api.ts`: every type an alias of the
 * generated schema, all HTTP through `api/client.ts`.
 *
 * **The 404 switch.** Every route answers 404 while `PREDICTIONS_ENABLED` is
 * off, so each read is `null` on a 404 (a normal answer, not an error) and
 * throws on any other failure.
 *
 * The model read (its key, `fetchModelRecord` and `ModelRecord`) lives in
 * `./available`, which the shell reads predictions' availability through
 * (`FRONTEND-065`); it is re-exported here under the same names.
 */

export type PredictionGame = components["schemas"]["PredictionGameOut"];
export type PredictionPick = components["schemas"]["PickOut"];
export type PickSide = components["schemas"]["PickIn"]["side"];
export type PredictionBoard = components["schemas"]["PredictionBoardOut"];
export type PredictionBoardEntry =
  components["schemas"]["PredictionBoardEntryOut"];
export type PredictionBoardMe = components["schemas"]["PredictionBoardMeOut"];
export type PredictionModelRow = components["schemas"]["PredictionModelRowOut"];

export type MyPick = components["schemas"]["MyPickOut"];
export type MyPicks = components["schemas"]["MyPicksOut"];
export type PickRecord = components["schemas"]["PickRecordOut"];

type MyPicksQuery =
  operations["list_my_picks_predictions_me_picks_get"]["parameters"]["query"];

/** A "Your picks" tab: `open` (locked but unsettled included) or `settled`. */
export type MyPicksState = NonNullable<NonNullable<MyPicksQuery>["state"]>;

type LeaderboardQuery =
  operations["get_leaderboard_predictions_leaderboards_get"]["parameters"]["query"];

/** Which leaderboard: the four values the read's key holds. */
export interface BoardChoice {
  board: NonNullable<LeaderboardQuery["board"]>;
  period: LeaderboardQuery["period"];
  key: string;
  scope: NonNullable<LeaderboardQuery["scope"]>;
}

/** The model record changes once a day: five minutes is fresh enough. */
const MODEL_STALE_TIME = 300_000;

/** Every predictions key sits under `PREDICTIONS_KEY_ROOT` (`./available`). */
export const predictionKeys = {
  /** The prefix a pick invalidates: every day and game entry. */
  games: () => [...PREDICTIONS_KEY_ROOT, "games"] as const,
  day: (day: string) => [...predictionKeys.games(), "day", day] as const,
  week: (from: string, to: string) =>
    [...predictionKeys.games(), "week", from, to] as const,
  game: (nbaGameId: number) =>
    [...predictionKeys.games(), "one", nbaGameId] as const,
  model: modelKey,
  leaderboard: ({ board, period, key, scope }: BoardChoice) =>
    [
      ...PREDICTIONS_KEY_ROOT,
      "leaderboard",
      board,
      period,
      key,
      scope,
    ] as const,
  myPicks: (season: string, state: MyPicksState) =>
    [...PREDICTIONS_KEY_ROOT, "me", "picks", season, state] as const,
  record: (userId: number, season: string) =>
    [...PREDICTIONS_KEY_ROOT, "record", userId, season] as const,
};

/**
 * The season ("2026-27") an Eastern `YYYY-MM-DD` day falls in; a season starts
 * on 1 August. Read from the string itself, never through `Date`, so the zone
 * the code runs in cannot move the day.
 */
function seasonOf(day: string): string {
  const start = Number(day.slice(0, 4)) - (day.slice(5) < "08" ? 1 : 0);
  return `${start}-${String(start + 1).slice(2)}`;
}

/** The days asked for in one go, and the request sent for each season's. */
interface DaysAsked {
  days: string[];
  reads: Map<string, Promise<PredictionGame[] | null>>;
}

let asked: DaysAsked | null = null;

/**
 * One Eastern day's games, or `null` on a 404. Days asked for in the same go
 * (the Schedule's visible days, on opening it and after a pick) share one
 * request per season, from the first to the last, and each keeps its own
 * query. **The answer may hold the other days' games too**: look a game up by
 * its `nba_game_id`, as `useDayPredictions` does.
 *
 * When a shared request fails, its days all fail, and each query's retry, on
 * its own timer, then asks for its day alone.
 */
export async function fetchPredictionDay(
  day: string,
): Promise<PredictionGame[] | null> {
  const { days, reads }: DaysAsked = (asked ??= { days: [], reads: new Map() });
  days.push(day);
  await null; // Every day of this go is in `days` after this.
  asked = null;

  const season = seasonOf(day);
  const span = days.filter((each) => seasonOf(each) === season).sort();
  const read =
    reads.get(season) ??
    fetchPredictionDays(season, span[0], span[span.length - 1]);
  reads.set(season, read);
  return read;
}

/**
 * The games from `from` to `to` (Eastern `YYYY-MM-DD` days, one season's), or
 * `null` on a 404: the rail card's week (FRONTEND-068). The season is the
 * caller's, `from`'s: a week that crosses 1 August holds no games after it.
 */
export async function fetchPredictionDays(
  season: string,
  from: string,
  to: string,
): Promise<PredictionGame[] | null> {
  const answer = await apiClient.GET("/predictions/games", {
    params: { query: { season, date_from: from, date_to: to } },
  });
  return answer.response.status === 404
    ? null
    : ok(answer, "/predictions/games").games;
}

/** One game's forecast and the viewer's pick, or `null` on a 404. */
// One game's forecast and pick: the shared read in `api/predictions.ts`.
export { fetchPredictionGame };

/**
 * One page of a leaderboard ([[0x09-predictions]] "Boards"), or `null` on a
 * 404. `beforeRank` is the previous page's `next_before_rank`, an opaque
 * cursor sent back unchanged; a refused one (422 `bad_cursor`) throws like
 * any other failure.
 */
export async function fetchLeaderboard(
  choice: BoardChoice,
  beforeRank: string | null,
): Promise<PredictionBoard | null> {
  const { board, period, key, scope } = choice;
  const query: LeaderboardQuery = { board, period, key, scope };
  if (beforeRank !== null) query.before_rank = beforeRank;
  const answer = await apiClient.GET("/predictions/leaderboards", {
    params: { query },
  });
  return answer.response.status === 404
    ? null
    : ok(answer, "/predictions/leaderboards");
}

/**
 * A leaderboard as pages, appended by Load more. A first page of `null` is
 * the flag off, and a `null` page has no next one.
 */
export function leaderboardQuery(choice: BoardChoice, enabled: boolean) {
  return infiniteQueryOptions({
    queryKey: predictionKeys.leaderboard(choice),
    queryFn: ({ pageParam }) => fetchLeaderboard(choice, pageParam),
    initialPageParam: null as string | null,
    getNextPageParam: (last) => last?.next_before_rank ?? undefined,
    enabled,
  });
}

/**
 * One page of the caller's own picks in a season (`GET /predictions/me/picks`),
 * newest first, or `null` on a 404. `beforeId` is the previous page's
 * `next_before_id`.
 */
export async function fetchMyPicks(
  season: string,
  state: MyPicksState,
  beforeId: number | null,
): Promise<MyPicks | null> {
  const query: NonNullable<MyPicksQuery> = { season, state };
  if (beforeId !== null) query.before_id = beforeId;
  const answer = await apiClient.GET("/predictions/me/picks", {
    params: { query },
  });
  return answer.response.status === 404
    ? null
    : ok(answer, "/predictions/me/picks");
}

/**
 * A tab of "Your picks" as pages, appended by Load more. A first page of
 * `null` is the flag off, and a `null` page has no next one.
 */
export function myPicksQuery(season: string, state: MyPicksState) {
  return infiniteQueryOptions({
    queryKey: predictionKeys.myPicks(season, state),
    queryFn: ({ pageParam }) => fetchMyPicks(season, state, pageParam),
    initialPageParam: null as number | null,
    getNextPageParam: (last) => last?.next_before_id ?? undefined,
    // A pick made on the Schedule shows on the next visit, not 30 s later.
    staleTime: 0,
  });
}

/** A user's record in a season, settled picks only, or `null` on a 404. */
export async function fetchPickRecord(
  userId: number,
  season: string,
): Promise<PickRecord | null> {
  const answer = await apiClient.GET("/predictions/users/{user_id}/record", {
    params: { path: { user_id: userId }, query: { season } },
  });
  return answer.response.status === 404
    ? null
    : ok(answer, `/predictions/users/${userId}/record`);
}

export function pickRecordQuery(userId: number, season: string) {
  return queryOptions({
    queryKey: predictionKeys.record(userId, season),
    queryFn: () => fetchPickRecord(userId, season),
  });
}

export function predictionDayQuery(day: string) {
  return queryOptions({
    queryKey: predictionKeys.day(day),
    queryFn: () => fetchPredictionDay(day),
    staleTime: 0,
  });
}

/** The rail card's week: stale at once, so a pick made since shows. */
export function predictionWeekQuery(season: string, from: string, to: string) {
  return queryOptions({
    queryKey: predictionKeys.week(from, to),
    queryFn: () => fetchPredictionDays(season, from, to),
    staleTime: 0,
  });
}

export function predictionGameQuery(nbaGameId: number) {
  return queryOptions({
    queryKey: predictionKeys.game(nbaGameId),
    queryFn: () => fetchPredictionGame(nbaGameId),
    staleTime: 0,
  });
}

export function modelRecordQuery() {
  return queryOptions({
    queryKey: predictionKeys.model(),
    queryFn: fetchModelRecord,
    staleTime: MODEL_STALE_TIME,
  });
}

/** Why a pick write was refused; the copy shown for each is the UI's. */
export type PickRefusalReason =
  "started" | "rate_limited" | "unknown_game" | "failed";

/**
 * A refused pick write. It never carries the server's text: only the reason,
 * which the UI turns into its own copy.
 */
export class PickRefused extends Error {
  readonly reason: PickRefusalReason;

  constructor(reason: PickRefusalReason) {
    super(`pick refused: ${reason}`);
    this.name = "PickRefused";
    this.reason = reason;
  }
}

function refusalReason(status: number, error: unknown): PickRefusalReason {
  if (status === 404) return "unknown_game";
  if (status === 429) return "rate_limited";
  if (
    status === 409 &&
    typeof error === "object" &&
    error !== null &&
    (error as { detail?: unknown }).detail === "pick_locked"
  )
    return "started";
  return "failed";
}

/** Run a write, turning a network failure into a `failed` refusal. */
async function send<T>(write: () => Promise<T>): Promise<T> {
  try {
    return await write();
  } catch {
    throw new PickRefused("failed");
  }
}

/** Pick `side` on a game; resolves to the saved pick. */
export async function savePick(
  nbaGameId: number,
  side: PickSide,
): Promise<PredictionPick> {
  const { data, error, response } = await send(() =>
    apiClient.PUT("/predictions/picks/{nba_game_id}", {
      params: { path: { nba_game_id: nbaGameId } },
      body: { side },
    }),
  );
  if (!response.ok || data === undefined)
    throw new PickRefused(refusalReason(response.status, error));
  return data;
}

/** Take back the viewer's pick on a game. A 204 has no body to read. */
export async function removePick(nbaGameId: number): Promise<void> {
  const { error, response } = await send(() =>
    apiClient.DELETE("/predictions/picks/{nba_game_id}", {
      params: { path: { nba_game_id: nbaGameId } },
    }),
  );
  if (!response.ok)
    throw new PickRefused(refusalReason(response.status, error));
}

/** After a pick write: every day and game entry, never the model. */
export function invalidateAfterPick(queryClient: QueryClient): Promise<void> {
  return queryClient.invalidateQueries({ queryKey: predictionKeys.games() });
}
