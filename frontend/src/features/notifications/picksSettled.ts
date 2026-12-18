import type { components } from "../../api/schema";

/**
 * The `picks_settled` notification's words (brief 52 decision 8), from the
 * counts on `NotificationOut.picks`.
 *
 * - Exactly "Your picks: C-W", correct then wrong ("Your picks: 6-4"). Voids
 *   and points are not shown beside them.
 * - A day with nothing but voids has no correct-wrong to show, so it keeps
 *   its own words. One void: "Your pick was not counted: the game was
 *   postponed." (the row has only `void_nba_game_id`, which names no teams).
 *   Several: "Your picks: 2 not counted: the games were postponed."
 */

export type PicksSettledCounts = Pick<
  components["schemas"]["PicksSummaryOut"],
  "won" | "lost" | "voided" | "points"
>;

/** The notification's sentence; the row makes it one link. */
export function picksSettledText({
  won,
  lost,
  voided,
}: PicksSettledCounts): string {
  if (won + lost === 0 && voided > 0) {
    if (voided === 1)
      return "Your pick was not counted: the game was postponed.";
    return `Your picks: ${voided} not counted: the games were postponed.`;
  }
  return `Your picks: ${won}-${lost}`;
}
