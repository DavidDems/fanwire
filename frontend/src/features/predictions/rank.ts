/**
 * The Rankings page's rank text (`FRONTEND-066`). Ranks are shared (ADR 0038
 * item 4: 1, 2, 2, 4): a shared rank reads "T-2" on screen beside the hidden
 * "Tied for 2nd".
 */
import type { PredictionBoardEntry } from "./api";

/** A board rank, as the generated schema types it. */
type Rank = PredictionBoardEntry["rank"];

/** The English ordinal: "1st", "2nd", "3rd", "4th", "11th", "21st". */
export function ordinal(n: number): string {
  const lastTwo = n % 100;
  if (lastTwo >= 11 && lastTwo <= 13) return `${n}th`;
  switch (n % 10) {
    case 1:
      return `${n}st`;
    case 2:
      return `${n}nd`;
    case 3:
      return `${n}rd`;
    default:
      return `${n}th`;
  }
}

/** The visible rank: "T-2" when shared, otherwise "2". */
export function rankText(rank: Rank, tied: boolean): string {
  return tied ? `T-${rank}` : String(rank);
}
