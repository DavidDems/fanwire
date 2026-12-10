import type { components } from "../../api/schema";

/**
 * The forecast's figures (FRONTEND-062, [[0x08l-frontend-predictions]]):
 * whole percents that always sum to 100, and the sentence a screen reader
 * hears in place of the visible abbreviations. The record page (FRONTEND-063)
 * shares `wholePercent` and `percentText`.
 */

type TeamRefOut = components["schemas"]["TeamRefOut"];
type CommunitySplitOut = components["schemas"]["CommunitySplitOut"];

/** The two sides' shares, whole percents summing to 100. */
export interface Split {
  home: number;
  away: number;
}

export type ForecastSide = "home" | "away";

/**
 * A 0..1 share as a whole percent. The API rounds its shares to 4 places, so
 * each is an exact number of basis points, rounded half up from them (0.645
 * is 65, 0.6449 is 64).
 */
export function wholePercent(share: number): number {
  const basisPoints = Math.round(share * 10_000);
  return Math.floor((basisPoints + 50) / 100);
}

/**
 * The home share is `wholePercent` of `home_win_prob`, clamped to 1..99 (a
 * forecast never reads as certain); the away share is the rest, so the two
 * are never rounded separately and always sum to 100.
 */
export function splitPercent(homeWinProb: number): Split {
  const home = Math.min(99, Math.max(1, wholePercent(homeWinProb)));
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

/**
 * The community's shares (FRONTEND-064): each 0..1 share rounded half up, as
 * `wholePercent` does, the away share the rest, so the two always sum to 100.
 * Never clamped: when every fan picked one side it is 100.
 */
export function communitySplit(homeShare: number): Split {
  const home = wholePercent(homeShare);
  return { home, away: 100 - home };
}

/** Below this many picks, the community line gives counts, never a percent. */
const COMMUNITY_PERCENT_MIN_PICKS = 10;

/**
 * The community line's words (FRONTEND-075), or `null` with no community or
 * no picks. From 10 picks: "64 % of 52 fans picked BOS", or "52 fans split
 * 50–50". Under 10, the larger side's count alone, rounded (the API rounds
 * its shares): "2 fans picked BOS", "1 fan picked BOS", or "2 fans split 1–1".
 */
export function communityText(
  community: CommunitySplitOut | null,
  home: TeamRefOut,
  away: TeamRefOut,
): string | null {
  if (community === null || community.picks === 0) return null;
  const { picks } = community;
  const split = communitySplit(community.home_share);
  const side = favourite(split);
  const team = (side === "home" ? home : away).abbreviation;
  if (picks >= COMMUNITY_PERCENT_MIN_PICKS)
    return split.home === split.away
      ? `${picks} fans split 50–50`
      : `${percentText(split[side])} of ${picks} fans picked ${team}`;
  const count = (share: number) => Math.round(picks * share);
  if (split.home === split.away)
    return `${picks} fans split ${count(community.home_share)}–${count(community.away_share)}`;
  const fans = count(community[side === "home" ? "home_share" : "away_share"]);
  return `${fans} ${fans === 1 ? "fan" : "fans"} picked ${team}`;
}
