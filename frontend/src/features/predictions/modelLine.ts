import type { PredictionModelRow } from "./api";

/** "1 pick", "3 picks": the count and the noun, plural unless one. */
export function plural(count: number, noun: string): string {
  return `${count} ${count === 1 ? noun : `${noun}s`}`;
}

/**
 * Our prediction's line under an empty Points board (FRONTEND-076):
 * "Our prediction, if it picked every game: 12 points, 8–4." Reads only the
 * row's points, won and lost.
 */
export function modelLineText(row: PredictionModelRow): string {
  return `Our prediction, if it picked every game: ${plural(row.points, "point")}, ${row.won}–${row.lost}.`;
}
