import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useId, type ReactNode } from "react";
import { Link } from "react-router-dom";

import { useAccount } from "../../auth/account";
import { Button } from "../../components/ui/Button";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { LinkChevron } from "../../components/ui/LinkChevron";
import { Skeleton } from "../../components/ui/Skeleton";
import { easternToday, seasonKey } from "../../lib/season";
import {
  leaderboardQuery,
  predictionWeekQuery,
  type PredictionBoard,
  type PredictionGame,
} from "./api";
import { comingSunday, monthKeyOf } from "./periods";
import { ordinal } from "./rank";
import styles from "./PicksThisWeek.module.css";

/**
 * "Your picks this week" (FRONTEND-068, ADR 0040 item 17): the home rail's
 * card, between the search box and Recent games. `HomeView` mounts it only
 * for an active account while predictions are available, so it never shows
 * even a skeleton with predictions off.
 *
 * **It counts; it doesn't list.** `GET /me/picks` pages newest first, so a
 * user who has picked next month's games would push this week's off its
 * first page. The card reads `GET /predictions/games` from today to the
 * coming Sunday (US Eastern, `periods.ts`) instead, one season's: each game
 * carries `my_pick` and `state`, so the open picks are an exact count from
 * one bounded read. Past days of the week hold no open picks, so starting at
 * today loses nothing.
 *
 * **The month rank** is the month's global points board, the Rankings page's
 * read and key, its first page only: "12th this month", "Tied for 12th this
 * month" when another loaded entry shares the rank, the picks still to
 * qualify, or the verified email the board needs.
 *
 * Either read answering 404 is predictions off: the card renders nothing.
 * Loading holds its height with `Skeleton` lines; a failure is an alert and
 * Retry, which reads again what failed.
 */
export function PicksThisWeek() {
  const account = useAccount();
  const headingId = useId();
  const today = easternToday();
  const week = useQuery(
    predictionWeekQuery(seasonKey(today), today, comingSunday(today)),
  );
  const board = useInfiniteQuery(
    leaderboardQuery(
      {
        board: "points",
        period: "month",
        key: monthKeyOf(today),
        scope: "global",
      },
      true,
    ),
  );

  const boardPage = board.data?.pages[0];
  if (account.status !== "active" || week.data === null || boardPage === null)
    return null;

  const retry = () => {
    if (week.isError) void week.refetch();
    if (board.isError) void board.refetch();
  };

  let body: ReactNode;
  if (week.isError || board.isError) {
    body = (
      <div className={styles.failure}>
        <InlineAlert>We could not load your picks just now.</InlineAlert>
        <Button type="button" variant="secondary" size="sm" onClick={retry}>
          Retry
        </Button>
      </div>
    );
  } else if (week.data === undefined || boardPage === undefined) {
    body = (
      <div className={styles.loading}>
        <Skeleton variant="line" />
        <Skeleton variant="line" />
      </div>
    );
  } else {
    const standing = standingText(boardPage);
    body = (
      <>
        <OpenCount games={week.data} />
        {standing === null ? null : (
          <p className={styles.standing}>{standing}</p>
        )}
      </>
    );
  }

  return (
    <section aria-labelledby={headingId} className={styles.card}>
      <h2 id={headingId}>Your picks this week</h2>
      {body}
      <p className={styles.links}>
        <Link to="/rankings">
          Rankings
          <LinkChevron />
        </Link>
        <Link to={`/profile/${account.profile.id}#picks`}>
          All your picks
          <LinkChevron />
        </Link>
      </p>
    </section>
  );
}

/** "3 open picks this week", or none with a way to the Schedule. */
function OpenCount({ games }: { games: PredictionGame[] }) {
  const open = games.filter(
    (game) => game.my_pick !== null && game.state === "open",
  ).length;
  if (open === 0)
    return (
      <p className={styles.count}>
        No open picks this week. <Link to="/schedule">Pick a game</Link>
      </p>
    );
  return (
    <p className={styles.count}>
      {`${open} open ${open === 1 ? "pick" : "picks"} this week`}
    </p>
  );
}

/** The viewer's line on the month board, or `null` when it has none. */
function standingText(board: PredictionBoard): string | null {
  const { me } = board;
  if (me === null) return null;
  if (me.needs_verified_email)
    return "Verify your email to appear on the leaderboard";
  if (me.rank === null)
    return me.picks_to_qualify > 0
      ? `${me.picks_to_qualify} more ${me.picks_to_qualify === 1 ? "pick" : "picks"} to qualify this month`
      : null;
  const { rank } = me;
  const tied = board.entries.some(
    (entry) => entry.rank === rank && entry.user.id !== me.user.id,
  );
  return `${tied ? "Tied for " : ""}${ordinal(rank)} this month`;
}
