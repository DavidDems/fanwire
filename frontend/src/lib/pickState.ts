/**
 * A pick's state in words, and the one place they are spelled (FRONTEND-064's
 * words, shared by FRONTEND-067's "Your picks" and FRONTEND-068's rail and
 * post cards): "Locks 7:30 PM ET", "Locked", "Won +14", "Lost", "Postponed,
 * not counted". The state is always a word, never colour alone.
 */

/** A pick's own status, as `PickOut` and `MyPickOut` carry it. */
export type PickStatus = "open" | "won" | "lost" | "void";

/** A game's state, as `PredictionGameOut.state` carries it. */
export type PickGameState = "open" | "locked" | "settled" | "void";

export interface PickStateInput {
  status: PickStatus;
  /** The pick's `lock_at`, an aware instant. */
  lockAt: string;
  /** Its `points_if_correct`. */
  points: number;
  /** The game's state when the caller has one; `/me/picks` has none. */
  gameState?: PickGameState | null;
}

/** From the lock until the pick is settled. */
export const LOCKED_TEXT = "Locked";

/** A void game: the pick does not count. */
export const POSTPONED_TEXT = "Postponed, not counted";

/**
 * `lock_at` is shown in US Eastern time whatever the viewer's zone; ICU puts
 * U+202F before "PM", replaced by a plain space.
 */
const LOCK_TIME = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  hour: "numeric",
  minute: "2-digit",
});

/** "Locks 7:30 PM ET". */
export function lockText(lockAt: string): string {
  return `Locks ${LOCK_TIME.format(new Date(lockAt)).replace(/ /g, " ")} ET`;
}

/** A settled pick's word: "Won +14", "Lost" or "Postponed, not counted". */
export function settledText(
  status: Exclude<PickStatus, "open">,
  points: number,
): string {
  if (status === "won") return `Won +${points}`;
  if (status === "lost") return "Lost";
  return POSTPONED_TEXT;
}

/**
 * A pick's state. A settled status decides alone. An open pick follows the
 * game's state when given (the server's lock, ADR 0039 item 2; a settled game
 * whose pick is not settled yet reads "Locked", ADR 0049 item 4); without one
 * the clock decides against `lockAt`.
 */
export function pickStateText(
  pick: PickStateInput,
  now: Date = new Date(),
): string {
  if (pick.status !== "open") return settledText(pick.status, pick.points);
  const { gameState } = pick;
  if (gameState === "void") return POSTPONED_TEXT;
  if (gameState === "locked" || gameState === "settled") return LOCKED_TEXT;
  if (gameState === "open") return lockText(pick.lockAt);
  return now.getTime() < new Date(pick.lockAt).getTime()
    ? lockText(pick.lockAt)
    : LOCKED_TEXT;
}
