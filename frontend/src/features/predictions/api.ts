import { queryOptions, type QueryClient } from "@tanstack/react-query";

import { apiClient } from "../../api/client";
import { ok } from "../../api/ok";
import type { components } from "../../api/schema";

/**
 * The predictions data layer ([[0x09-predictions]] Routes), in the pattern of
 * `api/schedule.ts` and `features/games/api.ts`: every type an alias of the
 * generated schema, all HTTP through `api/client.ts`.
 *
 * **The 404 switch.** Every route answers 404 while `PREDICTIONS_ENABLED` is
 * off, so each read is `null` on a 404 (a normal answer, not an error) and
 * throws on any other failure.
 */

export type PredictionGame = components["schemas"]["PredictionGameOut"];
export type PredictionPick = components["schemas"]["PickOut"];
export type PickSide = components["schemas"]["PickIn"]["side"];
export type ModelRecord = components["schemas"]["PredictionModelOut"];

/** The model record changes once a day: five minutes is fresh enough. */
const MODEL_STALE_TIME = 300_000;

/**
 * Every predictions key sits under this root. No key carries the viewer:
 * sign-out resets every query, and the game reads are stale at once so a page
 * mounted after sign-in reads the viewer's pick.
 */
export const PREDICTIONS_KEY_ROOT = ["predictions"] as const;

export const predictionKeys = {
  /** The prefix a pick invalidates: every day and game entry. */
  games: () => [...PREDICTIONS_KEY_ROOT, "games"] as const,
  day: (day: string) => [...predictionKeys.games(), "day", day] as const,
  game: (nbaGameId: number) =>
    [...predictionKeys.games(), "one", nbaGameId] as const,
  model: () => [...PREDICTIONS_KEY_ROOT, "model"] as const,
};

/**
 * The season ("2026-27") an Eastern `YYYY-MM-DD` day falls in; a season starts
 * on 1 August. Read from the string itself, never through `Date`, so the zone
 * the code runs in cannot move the day.
 */
function seasonOf(day: string): string {
  const year = Number(day.slice(0, 4));
  const month = Number(day.slice(5, 7));
  const start = month >= 8 ? year : year - 1;
  return `${start}-${String((start + 1) % 100).padStart(2, "0")}`;
}

/** The games of one Eastern day, or `null` on a 404. */
export async function fetchPredictionDay(
  day: string,
): Promise<PredictionGame[] | null> {
  const answer = await apiClient.GET("/predictions/games", {
    params: { query: { season: seasonOf(day), date_from: day, date_to: day } },
  });
  return answer.response.status === 404
    ? null
    : ok(answer, "/predictions/games").games;
}

/** One game's forecast and the viewer's pick, or `null` on a 404. */
export async function fetchPredictionGame(
  nbaGameId: number,
): Promise<PredictionGame | null> {
  const answer = await apiClient.GET("/predictions/games/{nba_game_id}", {
    params: { path: { nba_game_id: nbaGameId } },
  });
  return answer.response.status === 404
    ? null
    : ok(answer, `/predictions/games/${nbaGameId}`);
}

/** The model's record, or `null` on a 404. */
export async function fetchModelRecord(): Promise<ModelRecord | null> {
  const answer = await apiClient.GET("/predictions/model");
  return answer.response.status === 404
    ? null
    : ok(answer, "/predictions/model");
}

export function predictionDayQuery(day: string) {
  return queryOptions({
    queryKey: predictionKeys.day(day),
    queryFn: () => fetchPredictionDay(day),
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
