import { useQuery } from "@tanstack/react-query";
import { useId } from "react";

import type { components } from "../../api/schema";
import { predictionDayQuery, type PredictionGame } from "./api";
import {
  favourite,
  percentText,
  predictionSentence,
  splitPercent,
  type Split,
} from "./figures";
import styles from "./Forecast.module.css";

/**
 * What the Schedule page imports of predictions (FRONTEND-062): the day's
 * forecasts, and the line each card carries. FRONTEND-064 puts the pick
 * control inside `UpcomingPrediction`, so the Schedule page does not change
 * again.
 */

type TeamRefOut = components["schemas"]["TeamRefOut"];

export type { PredictionGame };

/**
 * One Eastern day's games by `nba_game_id`, or `null` while the read is
 * pending, on a 404 (the flag off) or on a failure: the page shows no
 * forecast then, and never an alert.
 */
export function useDayPredictions(
  day: string,
): Map<number, PredictionGame> | null {
  const { data } = useQuery(predictionDayQuery(day));
  if (data === undefined || data === null) return null;
  return new Map(data.map((game) => [game.nba_game_id, game]));
}

interface PredictionLineProps {
  prediction: PredictionGame;
  home: TeamRefOut;
  away: TeamRefOut;
}

/** The forecast's split, or `null` when the game has none to show. */
function splitOf(prediction: PredictionGame): Split | null {
  return prediction.our_prediction === null
    ? null
    : splitPercent(prediction.our_prediction.home_win_prob);
}

/** The favourite's abbreviation and its share, "BOS 64 %". */
function FavouriteFigure({
  split,
  home,
  away,
}: {
  split: Split;
  home: TeamRefOut;
  away: TeamRefOut;
}) {
  const side = favourite(split);
  return (
    <>
      {(side === "home" ? home : away).abbreviation}{" "}
      <span className={styles.figure}>{percentText(split[side])}</span>
    </>
  );
}

/**
 * A game not played yet: "Our prediction BOS 64 %", in a group named by the
 * full sentence (the visible line, abbreviated, is `aria-hidden`). Nothing
 * for a game with no forecast, or one void or already settled.
 */
export function UpcomingPrediction({
  prediction,
  home,
  away,
}: PredictionLineProps) {
  const sentenceId = useId();
  const split = splitOf(prediction);
  if (
    split === null ||
    (prediction.state !== "open" && prediction.state !== "locked")
  )
    return null;
  return (
    <div role="group" aria-labelledby={sentenceId}>
      {/* base.css's hidden-text class directly: the VisuallyHidden import moves a shared chunk. */}
      <span id={sentenceId} className="visually-hidden">
        {predictionSentence(split, home, away)}
      </span>
      <p aria-hidden="true" className={styles.cardLine}>
        Our prediction <FavouriteFigure split={split} home={home} away={away} />
      </p>
    </div>
  );
}

/**
 * A final game: "We gave NYK 55 %", plain text inside the card's one link, so
 * it becomes part of the link's name. Nothing unless the game is settled with
 * a forecast.
 */
export function FinalPrediction({
  prediction,
  home,
  away,
}: PredictionLineProps) {
  const split = splitOf(prediction);
  if (split === null || prediction.state !== "settled") return null;
  return (
    <span className={styles.cardLine}>
      We gave <FavouriteFigure split={split} home={home} away={away} />
    </span>
  );
}
