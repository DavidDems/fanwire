import type { components } from "../../api/schema";

/**
 * The forecast's figures (FRONTEND-062, [[0x08l-frontend-predictions]]):
 * whole percents that always sum to 100, and the sentence a screen reader
 * hears in place of the visible abbreviations.
 */

type TeamRefOut = components["schemas"]["TeamRefOut"];

/** The two sides' shares, whole percents summing to 100. */
export interface Split {
  home: number;
  away: number;
}

export type ForecastSide = "home" | "away";

/**
 * `home_win_prob` is rounded to 4 places by the API, so it is an exact number
 * of basis points. The home share is rounded half up from them and clamped to
 * 1..99 (a forecast never reads as certain); the away share is the rest, so
 * the two are never rounded separately and always sum to 100.
 */
export function splitPercent(homeWinProb: number): Split {
  const basisPoints = Math.round(homeWinProb * 10_000);
  const home = Math.min(99, Math.max(1, Math.floor((basisPoints + 50) / 100)));
  return { home, away: 100 - home };
}

/** "64 %": a no-break space before the sign, so a figure never wraps from it. */
export function percentText(value: number): string {
  return `${value} %`;
}

/** The side with the larger share; the home side at 50/50. */
export function favourite(split: Split): ForecastSide {
  return split.away > split.home ? "away" : "home";
}

/**
 * The accessible sentence, favourite first, by full name, with the word
 * percent: "Our prediction: Phoenix Suns 64 percent, Toronto Raptors 36
 * percent".
 */
export function predictionSentence(
  split: Split,
  home: TeamRefOut,
  away: TeamRefOut,
): string {
  const sides: [TeamRefOut, number][] =
    favourite(split) === "home"
      ? [
          [home, split.home],
          [away, split.away],
        ]
      : [
          [away, split.away],
          [home, split.home],
        ];
  return `Our prediction: ${sides
    .map(([team, share]) => `${team.name} ${share} percent`)
    .join(", ")}`;
}
