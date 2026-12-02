import type { components } from "../../api/schema";

/**
 * The `picks_settled` notification's words (FRONTEND-068, ADR 0040 items 6
 * and 7), from the counts NOTIFICATIONS-003 puts on `NotificationOut.picks`.
 *
 * - Won and lost: "Your picks: 6 won, 4 lost · +68 points", with
 *   " · 1 not counted" when any pick was void.
 * - Points are signed: "+" from 0 up, U+2212 for a negative run (a
 *   reversal), and "point" at exactly 1 or −1.
 * - One void alone: "Your pick was not counted: the game was postponed." The
 *   row has only `void_nba_game_id`, and no cheap read names its teams, so
 *   the game is not named (the Director's decision).
 * - Several voids alone: "Your picks: 2 not counted: the games were
 *   postponed." (the Director's default; ADR 0040 does not word it).
 *
 * Postponed is the only reason given for a void, as item 7 words it.
 */

export type PicksSettledCounts = Pick<
  components["schemas"]["PicksSummaryOut"],
  "won" | "lost" | "voided" | "points"
>;

const MINUS = "−";

function signedPoints(points: number): string {
  const sign = points < 0 ? MINUS : "+";
  const unit = Math.abs(points) === 1 ? "point" : "points";
  return `${sign}${Math.abs(points)} ${unit}`;
}

/** The notification's sentence; the row makes it one link. */
export function picksSettledText({
  won,
  lost,
  voided,
  points,
}: PicksSettledCounts): string {
  if (won + lost === 0 && voided > 0) {
    if (voided === 1)
      return "Your pick was not counted: the game was postponed.";
    return `Your picks: ${voided} not counted: the games were postponed.`;
  }
  const counts = `Your picks: ${won} won, ${lost} lost · ${signedPoints(points)}`;
  return voided >= 1 ? `${counts} · ${voided} not counted` : counts;
}
