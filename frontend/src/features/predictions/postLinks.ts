/**
 * "Share" on a pick (`FRONTEND-068`, ADR 0046 item 7): the composer's
 * pre-filled address for a pick, `/compose?link=pick&ref=<pick id>&game=<nba
 * game id>` (`FRONTEND-013`'s contract, `0x08c-frontend-compose.md`), reached
 * by address only, never by import ([[0x00-architecture]] Connection rule).
 * The game is how compose checks the pick: there is no single-pick read, so
 * it reads `GET /predictions/games/{nba_game_id}` and compares its `my_pick`.
 * This is the one file of `features/predictions/` that names compose's path.
 */

import type { MyPick } from "./api";

const COMPOSE_PATH = "/compose";

/** Compose a post sharing `pick`, found through its game. */
export function sharePickHref(
  pick: Pick<MyPick, "id" | "nba_game_id">,
): string {
  const query = new URLSearchParams({
    link: "pick",
    ref: String(pick.id),
    game: String(pick.nba_game_id),
  });
  return `${COMPOSE_PATH}?${query.toString()}`;
}
