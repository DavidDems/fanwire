import { useQuery } from "@tanstack/react-query";
import { useId } from "react";
import { Link } from "react-router-dom";

import type { components } from "../../api/schema";
import { LinkChevron } from "../../components/ui/LinkChevron";
import { predictionGameQuery } from "./api";
import {
  favourite,
  percentText,
  predictionSentence,
  splitPercent,
} from "./figures";
import styles from "./Forecast.module.css";

type TeamRefOut = components["schemas"]["TeamRefOut"];

export interface GameForecastProps {
  /** The game detail's `nba_game_id`, the key the predictions API reads by. */
  nbaGameId: number;
  home: TeamRefOut;
  away: TeamRefOut;
}

/**
 * The game page's "Our prediction" (FRONTEND-062, ADR 0040 item 12): the
 * forecast frozen at tip-off of a settled game, as text first ("We gave
 * Phoenix Suns 64 %"), then a neutral two-part bar between the two figures,
 * then the link to the model's record.
 *
 * **The 404 switch.** It renders nothing while its read is pending, when the
 * read answers 404 (the flag off) or fails, when the game has no forecast,
 * and for a game that is not settled: the page reads exactly as without
 * predictions, and a failure never shows an alert.
 *
 * The group is named by a hidden sentence that is also its readable content
 * (full names, the word percent); the visible label and the abbreviated line
 * are `aria-hidden`, so a screen reader meets the sentence once.
 */
export function GameForecast({ nbaGameId, home, away }: GameForecastProps) {
  const sentenceId = useId();
  const { data } = useQuery(predictionGameQuery(nbaGameId));
  const forecast = data?.state === "settled" ? data.our_prediction : null;
  if (forecast === null || forecast === undefined) return null;

  const split = splitPercent(forecast.home_win_prob);
  const favoured = favourite(split) === "home" ? home : away;
  return (
    <div className={styles.forecast}>
      <p className={styles.text}>
        We gave {favoured.name}{" "}
        <span className={styles.figure}>
          {percentText(split[favourite(split)])}
        </span>
      </p>
      <div role="group" aria-labelledby={sentenceId} className={styles.group}>
        {/* base.css's hidden-text class directly: the VisuallyHidden import moves a shared chunk. */}
        <span id={sentenceId} className="visually-hidden">
          {predictionSentence(split, home, away)}
        </span>
        <p aria-hidden="true" className={styles.label}>
          Our prediction
        </p>
        <p aria-hidden="true" className={styles.split}>
          {away.abbreviation}{" "}
          <span className={styles.figure}>{percentText(split.away)}</span>{" "}
          <span className={styles.bar}>
            <span
              className={styles.away}
              style={{ inlineSize: `${split.away}%` }}
            />
            <span
              className={styles.home}
              style={{ inlineSize: `${split.home}%` }}
            />
          </span>{" "}
          <span className={styles.figure}>{percentText(split.home)}</span>{" "}
          {home.abbreviation}
        </p>
        <p className={styles.more}>
          <Link to="/predictions/model">
            How accurate is this?
            <LinkChevron />
          </Link>
        </p>
      </div>
    </div>
  );
}
