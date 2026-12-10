import { keepPreviousData, useInfiniteQuery } from "@tanstack/react-query";
import { format, parseISO } from "date-fns";
import { useEffect, useId, useRef, useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { Button } from "../../components/ui/Button";
import { Card } from "../../components/ui/Card";
import { EmptyState } from "../../components/ui/EmptyState";
import { InlineAlert } from "../../components/ui/InlineAlert";
import { SegmentedTabs } from "../../components/ui/SegmentedTabs";
import { StatusLine } from "../../components/ui/StatusLine";
import { TeamIcon } from "../../components/ui/TeamIcon";
import { VisuallyHidden } from "../../components/ui/VisuallyHidden";
import { pickStateText } from "../../lib/pickState";
import { easternToday, seasonKey } from "../../lib/season";
import { useComposeLinkState } from "../../routes/modal-flow";
import {
  myPicksQuery,
  type MyPick,
  type MyPicks,
  type MyPicksState,
} from "./api";
import { usePredictionsAvailable } from "./available";
import { sharePickHref } from "./postLinks";
import styles from "./YourPicks.module.css";

/**
 * "Your picks" (FRONTEND-067, ADR 0040 item 16): the signed-in user's own
 * picks this season on their own profile, `GET /predictions/me/picks` being
 * the caller's. Open (locked but unsettled included) then Settled, newest
 * first as the API answers, paged by `before_id`.
 *
 * A pick carries its teams and no game state, so no teams read is made and
 * the clock decides "Locks…" against "Locked" (`lib/pickState`). A 404 is
 * predictions off: nothing is rendered, and the profile looks as before.
 * Until the first read answers there is only the loading line; the section
 * comes with the answer, and a tab change keeps it (and the tabs) mounted,
 * the panel loading on its own.
 *
 * Each row but a void one has "Share" (FRONTEND-068, ADR 0046 item 7): a
 * link to compose's pre-filled pick address (`postLinks.ts`), opening as the
 * Compose dialog over the profile, as the game page's "Post about this" does.
 * The server refuses a void pick (`pick_void`), so a void row offers none.
 *
 * `/profile/<own id>#picks` (the `picks_settled` notification, the rail
 * card) focuses the heading once, when the section has rendered: React
 * Router does not scroll to a hash, and focus scrolls the heading into view.
 */

const TABS: { id: MyPicksState; label: string }[] = [
  { id: "open", label: "Open" },
  { id: "settled", label: "Settled" },
];

/**
 * "Your picks" on the own profile. It waits for the app-wide availability read
 * (`usePredictionsAvailable`, FRONTEND-065) before reading the picks, so with
 * predictions off the profile never shows even a loading line (the 404 switch,
 * `0x08l-frontend-predictions.md`).
 */
export function YourPicks() {
  return usePredictionsAvailable() ? <YourPicksSection /> : null;
}

function YourPicksSection() {
  const [state, setState] = useState<MyPicksState>("open");
  const season = seasonKey(easternToday());
  const read = usePicks(season, state);
  const headingId = useId();
  const heading = useRef<HTMLHeadingElement>(null);
  const focused = useRef(false);
  const { hash } = useLocation();
  const off = read.data?.pages[0] === null;
  const shown = !off && (read.data !== undefined || read.isError);

  useEffect(() => {
    if (hash !== "#picks" || focused.current || !shown) return;
    focused.current = true;
    heading.current?.focus();
  }, [hash, shown]);

  if (off) return null;
  if (!shown) return <StatusLine>Loading your picks…</StatusLine>;

  return (
    <section id="picks" aria-labelledby={headingId} className={styles.section}>
      <h2 id={headingId} ref={heading} tabIndex={-1}>
        Your picks
      </h2>
      <SegmentedTabs
        label="Picks"
        tabs={TABS}
        value={state}
        onChange={(id) => setState(id as MyPicksState)}
      >
        <div className={styles.panel}>
          <PicksRead state={state} read={read} />
        </div>
      </SegmentedTabs>
    </section>
  );
}

/**
 * A tab's read: its pages, appended by Load more. A tab change keeps the
 * previous tab's answer as a placeholder, so the section stays mounted.
 */
function usePicks(season: string, state: MyPicksState) {
  return useInfiniteQuery({
    ...myPicksQuery(season, state),
    placeholderData: keepPreviousData,
  });
}

type PicksReadResult = ReturnType<typeof usePicks>;

function Failure({ onRetry }: { onRetry: () => void }) {
  return (
    <div className={styles.failure}>
      <InlineAlert>We could not load your picks just now.</InlineAlert>
      <Button type="button" variant="secondary" size="sm" onClick={onRetry}>
        Retry
      </Button>
    </div>
  );
}

function Empty({ state }: { state: MyPicksState }) {
  return (
    <EmptyState>
      {state === "open" ? (
        <>
          No open picks. Pick a game on the{" "}
          <Link to="/schedule" className={styles.sentenceLink}>
            Schedule
          </Link>
          .
        </>
      ) : (
        "No settled picks yet."
      )}
    </EmptyState>
  );
}

function PicksRead({
  state,
  read,
}: {
  state: MyPicksState;
  read: PicksReadResult;
}) {
  const retry = () => void read.refetch();
  const pages = (read.data?.pages ?? []).filter(
    (page): page is MyPicks => page !== null,
  );

  if (pages.length === 0 || read.isPlaceholderData) {
    if (read.isError) return <Failure onRetry={retry} />;
    return <StatusLine>Loading your picks…</StatusLine>;
  }

  const picks = pages.flatMap((page) => page.picks);
  const last = pages[pages.length - 1];
  const now = new Date();

  return (
    <>
      {picks.length === 0 ? (
        <Empty state={state} />
      ) : (
        <Card>
          <ul className={styles.list}>
            {picks.map((pick) => (
              <PickRow key={pick.id} pick={pick} now={now} />
            ))}
          </ul>
        </Card>
      )}
      {read.isError ? <Failure onRetry={retry} /> : null}
      {last.next_before_id !== null ? (
        <Button
          type="button"
          variant="secondary"
          size="md"
          className={styles.loadMore}
          disabled={read.isFetchingNextPage}
          onClick={() => void read.fetchNextPage()}
        >
          Load more
        </Button>
      ) : null}
    </>
  );
}

/**
 * `game_date` is an Eastern date, not an instant: `parseISO` reads it as local
 * midnight, where `new Date(...)` would read UTC and show the day before west
 * of Greenwich.
 */
function gameDay(value: string): string {
  return format(parseISO(value), "EEE d MMM");
}

function TeamCode({ abbreviation }: { abbreviation: string }) {
  return (
    <span className={styles.team}>
      <TeamIcon abbreviation={abbreviation} size="sm" />
      {abbreviation}
    </span>
  );
}

/** "BOS at MIA": away at home, from `side` (home: `picked_team` is home). */
function Matchup({ pick }: { pick: MyPick }) {
  const { picked_team: picked, opponent } = pick;
  if (picked === null || opponent === null)
    return <span className={styles.matchup}>Game unavailable</span>;
  const [away, home] =
    pick.side === "home" ? [opponent, picked] : [picked, opponent];
  return (
    <span className={styles.matchup}>
      <TeamCode abbreviation={away.abbreviation} /> at{" "}
      <TeamCode abbreviation={home.abbreviation} />
    </span>
  );
}

/** "Share", named for the game: "Share your pick for BOS at MIA". */
function ShareLink({ pick }: { pick: MyPick }) {
  const composeState = useComposeLinkState();
  const { picked_team: picked, opponent } = pick;
  const game =
    picked === null || opponent === null
      ? ""
      : pick.side === "home"
        ? ` for ${opponent.abbreviation} at ${picked.abbreviation}`
        : ` for ${picked.abbreviation} at ${opponent.abbreviation}`;
  return (
    <Link
      to={sharePickHref(pick)}
      state={composeState}
      className={styles.share}
    >
      Share <VisuallyHidden>{`your pick${game}`}</VisuallyHidden>
    </Link>
  );
}

function PickRow({ pick, now }: { pick: MyPick; now: Date }) {
  return (
    <li className={styles.row}>
      <span className={styles.game}>
        <Matchup pick={pick} />
        <span className={styles.date}>{gameDay(pick.game_date)}</span>
      </span>
      <span className={styles.points}>+{pick.points_if_correct}</span>
      {pick.picked_team === null ? null : (
        <span className={styles.pick}>Your pick: {pick.picked_team.name}</span>
      )}
      <span className={styles.state}>
        {pickStateText(
          {
            status: pick.status,
            lockAt: pick.lock_at,
            points: pick.points_if_correct,
          },
          now,
        )}
      </span>
      {pick.status === "void" ? null : <ShareLink pick={pick} />}
    </li>
  );
}
