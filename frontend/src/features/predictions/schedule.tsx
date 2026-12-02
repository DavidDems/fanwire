import { useQuery } from "@tanstack/react-query";
import { useId } from "react";

import type { components } from "../../api/schema";
import { useAccount } from "../../auth/account";
import { predictionDayQuery, type PredictionGame } from "./api";
import {
  favourite,
  percentText,
  predictionSentence,
  splitPercent,
  type Split,
} from "./figures";
import styles from "./Forecast.module.css";
import {
  CommunityLine,
  PickControl,
  PickOutcome,
  PostponedPick,
  SignInToPick,
} from "./PickControl";

/**
 * What the Schedule page imports of predictions (FRONTEND-062): the day's
 * forecasts, and the lines each card carries. FRONTEND-064 puts the pick
 * (`PickControl.tsx`) inside `UpcomingPrediction` and `FinalPrediction`, so
 * the Schedule page does not change again.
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
 * The forecast line of a game not played yet: "Our prediction BOS 64 %", in a
 * group named by the full sentence (the visible line, abbreviated, is
 * `aria-hidden`). Nothing for a game with no forecast.
 */
function UpcomingForecast({ prediction, home, away }: PredictionLineProps) {
  const sentenceId = useId();
  const split = splitOf(prediction);
  if (split === null) return null;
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
 * A game not played yet (an upcoming card, a block, so controls may go in
 * it). Open or locked: the forecast line, then the pick, by account
 * (`useAccount()`): the control for an active member, "Sign in to pick" for a
 * guest while the game is open, nothing for any other account; then, once
 * locked, what fans picked. Void: "Postponed, not counted" when the member
 * had picked, and nothing else.
 */
export function UpcomingPrediction({
  prediction,
  home,
  away,
}: PredictionLineProps) {
  const account = useAccount();
  const { state } = prediction;
  const member = account.status === "active";
  if (state === "void")
    return member && prediction.my_pick !== null ? <PostponedPick /> : null;
  if (state !== "open" && state !== "locked") return null;
  const teams = { home, away };
  return (
    <>
      <UpcomingForecast prediction={prediction} {...teams} />
      {member ? (
        <PickControl prediction={prediction} {...teams} />
      ) : account.status === "anonymous" && state === "open" ? (
        <SignInToPick />
      ) : null}
      {state === "locked" ? (
        <CommunityLine community={prediction.community} {...teams} />
      ) : null}
    </>
  );
}

/**
 * A final game, text only, inside the card's one link: "We gave NYK 55 %"
 * when settled with a forecast, then an active member's pick ("You picked
 * NYK" and its badge) and what fans picked. Void: "Postponed, not counted"
 * when the member had picked.
 */
export function FinalPrediction({
  prediction,
  home,
  away,
}: PredictionLineProps) {
  const account = useAccount();
  const pick = account.status === "active" ? prediction.my_pick : null;
  if (prediction.state === "void")
    return pick === null ? null : <PostponedPick />;
  if (prediction.state !== "settled") return null;
  const split = splitOf(prediction);
  return (
    <>
      {split === null ? null : (
        <span className={styles.cardLine}>
          We gave <FavouriteFigure split={split} home={home} away={away} />
        </span>
      )}
      {pick === null ? null : (
        <PickOutcome pick={pick} home={home} away={away} />
      )}
      <CommunityLine community={prediction.community} home={home} away={away} />
    </>
  );
}
