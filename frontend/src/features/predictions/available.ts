import { useQuery } from "@tanstack/react-query";

import { apiClient } from "../../api/client";
import { ok } from "../../api/ok";
import type { components } from "../../api/schema";

/**
 * Are predictions available? The one predictions read the app's shell makes
 * (`FRONTEND-065`), kept out of `api.ts` because the shell is in the entry and
 * `api.ts` rides in the lazy pages' chunks (`routes/schedule-lazy.test.ts`).
 *
 * It owns the model read that both the shell and the record page
 * (`FRONTEND-063`) use: the key `["predictions", "model"]` and
 * `fetchModelRecord`. `api.ts` re-exports them, so the two share one cache
 * entry and one request per app load.
 *
 * The 404 switch (`wiki/CodeContext/Modules/0x08l-frontend-predictions.md`
 * "The 404 switch"): the record is `null` on a 404 and the read throws on any
 * other failure; predictions are available only when it answers a record.
 */

export type ModelRecord = components["schemas"]["PredictionModelOut"];

/**
 * Every predictions key sits under this root. No key carries the viewer:
 * sign-out resets every query, and the game reads are stale at once so a page
 * mounted after sign-in reads the viewer's pick.
 */
export const PREDICTIONS_KEY_ROOT = ["predictions"] as const;

/** The model record's key, shared by the shell's read and the record page. */
export const modelKey = () => [...PREDICTIONS_KEY_ROOT, "model"] as const;

/** The model's record, or `null` on a 404. */
export async function fetchModelRecord(): Promise<ModelRecord | null> {
  const answer = await apiClient.GET("/predictions/model");
  return answer.response.status === 404
    ? null
    : ok(answer, "/predictions/model");
}

/**
 * `true` once `GET /predictions/model` has answered a record; `false` while
 * it is pending, after a 404 and after a failure. Read once per app load:
 * never retried and never stale.
 */
export function usePredictionsAvailable(): boolean {
  const { data } = useQuery({
    queryKey: modelKey(),
    queryFn: fetchModelRecord,
    retry: false,
    staleTime: Infinity,
  });
  return data !== undefined && data !== null;
}
