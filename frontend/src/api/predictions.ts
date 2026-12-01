import { apiClient } from "./client";
import { ok } from "./ok";
import type { components } from "./schema";

/**
 * The one shared predictions read (FRONTEND-068): one game's forecast and the
 * viewer's pick, `GET /predictions/games/{nba_game_id}`. Here in `src/api/`
 * because two features read it and neither may import the other:
 * `features/predictions` (the game page's forecast, re-exported from its
 * `api.ts`) and `features/compose` (a shared pick's address check, which
 * `components/stats-nav/stats-nav-lazy.test.ts` keeps on shared fetchers).
 */
export type PredictionGameOut = components["schemas"]["PredictionGameOut"];

/** One game, or `null` on a 404 (predictions off, or no such game). */
export async function fetchPredictionGame(
  nbaGameId: number,
): Promise<PredictionGameOut | null> {
  const answer = await apiClient.GET("/predictions/games/{nba_game_id}", {
    params: { path: { nba_game_id: nbaGameId } },
  });
  return answer.response.status === 404
    ? null
    : ok(answer, `/predictions/games/${nbaGameId}`);
}
